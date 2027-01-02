# @arabizer-part indent=0
# =====================================================================
# ترجمة الشاشة (OCR) — لأي لعبة لا يدعم البرنامج محركها
#   نصوّر نافذة اللعبة ← نقرأ النص (Vision المدمج في الماك / Tesseract على لينكس وستيم دك)
#   ← نترجم (مع ذاكرة لكل لعبة) ← الواجهة تعرض العربية فوق النص في طبقة شفافة تتبع النافذة.
# هذا الجزء بلا Qt (يُفحص في tests/test_core.py)؛ الطبقة نفسها في ui/screen_overlay.py.
# =====================================================================
SCREEN_DIR = os.path.join(CACHE_DIR, "screen")
SCREEN_HOTKEY_DEFAULT = "Ctrl+Alt+A"  # على الماك تعني ⌘⌥A (Qt يسمّي ⌘ «Ctrl»)
SCREEN_PAD_COMBO = ("back", "rb")     # يد التحكم: View/Select + R1 معاً
SHOT_HOTKEY_DEFAULT = "Ctrl+Shift+S"  # تصوير اللعبة للتقرير (⌘⇧S على الماك)
SCREEN_REGION_HOTKEY = "Ctrl+Alt+R"    # تحديد مناطق الترجمة أثناء اللعب (⌘⌥R على الماك)
SCREEN_REGIONS_MAX = 3

# لغة اللعبة (من الإعدادات) ← لغة القراءة
_TESS_LANG = {"auto": "eng", "en": "eng", "ja": "jpn", "zh": "chi_sim", "zh-CN": "chi_sim", "zh-TW": "chi_tra",
              "ko": "kor", "ru": "rus", "fr": "fra", "de": "deu", "es": "spa", "it": "ita", "pt": "por",
              "pl": "pol", "tr": "tur", "vi": "vie", "id": "ind", "nl": "nld", "th": "tha"}
_VISION_LANG = {"auto": ["en-US"], "en": ["en-US"], "ja": ["ja-JP", "en-US"], "zh": ["zh-Hans", "en-US"],
                "zh-CN": ["zh-Hans", "en-US"], "zh-TW": ["zh-Hant", "en-US"], "ko": ["ko-KR", "en-US"],
                "ru": ["ru-RU", "en-US"], "fr": ["fr-FR"], "de": ["de-DE"], "es": ["es-ES"], "it": ["it-IT"],
                "pt": ["pt-BR"], "uk": ["uk-UA"], "vi": ["vi-VT"],
                "detect": ["en-US", "ja-JP", "ko-KR", "zh-Hans"]}  # يعرف اللغة بنفسه (macOS 13 فأحدث): screen_look


def tess_lang(src):
    src = (src or "auto").strip()
    return _TESS_LANG.get(src) or _TESS_LANG.get(src.split("-")[0]) or "eng"


def vision_langs(src):
    src = (src or "auto").strip()
    return _VISION_LANG.get(src) or _VISION_LANG.get(src.split("-")[0]) or ["en-US"]


# ---------------- تنظيف ما قرأه OCR وتجميعه في فقرات ----------------
_OCR_JUNK_EDGE = re.compile(r"^[\s|¦_~`•·°»«<>=\\/]+|[\s|¦_~`•°»«<>=\\/]+$")


def clean_ocr(s):
    s = (s or "").replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = re.sub(r"(\w)-\s+(\w)", r"\1\2", s)  # كلمة قُسمت بين سطرين
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\bO(?=u(?:i[ct]|iet|ee|al|ant|ar|esti|ot))", "Q", s)  # Quit تُقرأ Ouit في الخطوط المزخرفة
    return _OCR_JUNK_EDGE.sub("", s).strip()


def _number_like(t):
    """عدد رسمه خط اللعبة كالحروف فقرأه القارئ حروفاً: o(o) هي 0(0)، وI(-I) هي 1(-1). كلمات (Oil، I) ليست كذلك."""
    if re.fullmatch(r"I{2,3}", t):
        return True  # 11، أو رقم جزء: كلاهما يبقى كما هو
    t = re.sub(r"[ıІ]", "I", re.sub(r"[зЗ]", "3", t).replace("б", "6"))  # الرقم نفسه قُرئ أحياناً حرفاً روسياً
    return bool(re.fullmatch(r"[\doOIl|i()\[\]+\-−%/.,:\s]+", t) and re.search(r"[\d()\[\]+%/]", t)
                and not re.search(r"(?![oO]{3})[oOIl|i]{3}", t))


# «السعر: 13»: اسم حقل قصير يبدأ بحرف كبير، ثم قيمته
_FIELD_RX = re.compile(r"(?:^|\s)([A-Z][\w'’]*(?: [A-Za-z][\w'’]*){0,2}):(?=\s*\S)")


# حقول قيمتها عدد: ما قُرئ حروفاً بعدها رقم أخطأه القارئ («Price: no» هي 10)
_COUNT_RX = r"(Price|Cost|Quantity|Amount|Qty|Discount)"


def fix_fields(text):
    """نقطتا الحقل كما كُتبتا في اللعبة: «Quantitya: 3» و«Discount; 49» و«Discount:/33» ← «Quantity: 3» و«Discount: 49» و«Discount: 33»."""
    return re.sub(r"\b%s(?:a?:|a|;)[\s/|\\]*(?=\d)" % _COUNT_RX, r"\1: ", text)


def _lost_count(t):
    """عدد لم يُقرأ: «Quantity: az». الأصل على الشاشة أصدق من ترجمة رقم خاطئ."""
    return bool(re.fullmatch(_COUNT_RX + r"(?:[ad]{1,2}|:\s*(?:/\s*\S*|[^\W\d]{1,2}))", t))


def ocr_worth(s):
    """نص يستحق الترجمة؟ (لا أرقام ولا رموز ولا نص عربي أصلاً ولا معرّفات/تواريخ)."""
    t = (s or "").strip()
    if not t or has_arabic(t) or _lost_count(t):
        return False
    if _CJK_RX.search(t):  # 「はい。」: أكثرها علامات، وهي جواب كامل
        t = re.sub(r"[\u3000-\u303f\uff01-\uff0f\uff1a-\uff1f\u30fb]", "", t)
    letters = sum(1 for c in t if c.isalpha())
    if letters < 2 or _number_like(t):
        return False
    vis = sum(1 for c in t if not c.isspace())
    if letters < 0.5 * vis:
        return False
    if sum(1 for c in t if not (c.isalnum() or c.isspace() or c in ".,!?'\"-:;()…")) > 0.2 * vis:
        return False  # رموز كثيرة (tA/•A/Fo): قراءة خاطئة لشعار أو صورة
    if not re.search(r"[aeiouyAEIOUY]", t) and re.fullmatch(r"[A-Za-z\s]+", t) and len(t) > 3:
        return False  # «Ttrrnn» ومثلها: ضجيج قراءة لا كلمات
    try:
        if is_data_text(t):
            return False
    except Exception:  # noqa
        pass
    return True


SCREEN_SIG_SIZE = (96, 54)  # صورة مصغّرة رمادية لكشف التغيّر بين لقطتين


def screen_changed(old, new, cell=14, cells=2):
    """هل تغيّرت اللقطة؟ old/new بايتات الصورة المصغّرة (SCREEN_SIG_SIZE لكل منطقة).
    كان المقياس متوسط الفرق (< 1.2 = لم تتغير): سطر حوار جديد في صندوق الحوار يغيّر خلايا قليلة بقوة ومتوسطه
    ~0.2، فلم تُقرأ الشاشة ثانية بعد أول جملة («تبدأ ثم تتوقف» — تقرير الماك). الآن: خليتان تغيّرتا بوضوح تكفيان."""
    if old is None or len(old) != len(new) or not new:
        return True
    strong = 0
    total = 0
    for a, b in zip(old, new):
        d = abs(a - b)
        total += d
        if d > cell:
            strong += 1
            if strong >= cells:
                return True
    return total / float(len(new)) >= 1.2


def _lum(c):
    """السطوع النسبي (WCAG) لحساب التباين."""
    v = [x / 255.0 for x in c]
    v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


def contrast(a, b):
    a, b = sorted((_lum(a), _lum(b)))
    return (b + 0.05) / (a + 0.05)


def _dominant(px):
    """(اللون الأكثر تكراراً، نسبته): متوسط أكبر مجموعة ألوان متقاربة."""
    if not px:
        return None, 0.0
    groups = {}
    for c in px:
        groups.setdefault((c[0] >> 5, c[1] >> 5, c[2] >> 5), []).append(c)
    g = max(groups.values(), key=len)
    m = tuple(sum(c[i] for c in g) // len(g) for i in range(3))
    near = [c for c in px if _dist(c, m) < 40]  # لون على حد مجموعتين لا ينقسم
    return tuple(sum(c[i] for c in near) // len(near) for i in range(3)) if near else m, len(near) / float(len(px))


def _dist(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2]))


def text_look(px, w, h, pad, cols=16, rows=4):
    """ما يلزم لمحو النص وكتابة العربية مكانه، من صورة اللعبة نفسها. px: بكسلات RGB لمنطقة النص مع هامش pad حولها.
    يعيد {"bg": rows صفوف كل صف cols ألوان (خلفية النص بلا حروفه)، "fg": لون النص الأصلي، "base": لون الخلفية الغالب،
    "box": لون صندوق من ألوان ما حول النص، "faint": النص باهت فوق بعض الخلفية فيحتاج ظلاً، "busy": كم تتفاوت الألوان حول النص (0 = لون واحد أو تدرّج ناعم)}، أو None."""
    if w < cols or h < 2 * pad + rows or len(px) < w * h * 3:
        return None
    at = [[(px[i], px[i + 1], px[i + 2]) for i in range(y * w * 3, (y + 1) * w * 3, 3)] for y in range(h)]
    inner = [c for row in at[pad:h - pad] for c in row]
    base, share = _dominant(inner)
    side, busy = [], []
    for band in (at[:pad], at[h - pad:]):
        far = 0
        for k in range(cols):
            seg = sorted((c for r in band for c in r[k * w // cols:(k + 1) * w // cols]), key=sum)
            c = seg[len(seg) // 2]
            side.append(c)
            far += sum(_dist(p, c) for p in seg) / float(len(seg))
        busy.append(far / cols)
    mean = tuple(sum(c[i] for c in side) // len(side) for i in range(3))
    edge = [c for band in (at[:pad], at[h - pad:]) for r in band for c in r]
    if share < 0.6 and sum(_dist(c, base) < 40 for c in edge) < 0.12 * len(edge):
        base = mean  # الأكثر تكراراً داخل المربع لا يظهر حوله: هو الحبر (حروف سميكة، أو نص فوق رسم) لا الخلفية
    elif 0.25 < share < 0.65:
        base = _under_rim(at[pad:h - pad], inner, base) or base
    # لون النص: الأكثر تكراراً بين البعيد عن الخلفية (حواف الحروف الممزوجة أقل من لبّها)
    d = [(min(_dist(c, mean), _dist(c, base)), c) for c in inner]
    top = max(x for x, _c in d)
    inks = [c for x, c in d if x >= max(50, top * 0.7)]
    fg = _dominant(inks)[0]
    rim, sure = None, False  # حد الحروف أو ظلها: لون في الجهة الأخرى من الخلفية (أسود حول أخضر فوق رمادي)
    if fg and share >= 0.3:
        up = sum(fg) > sum(base)
        rest = [c for x, c in d if x >= 45 and (sum(c) > sum(base)) != up]
        rim = _dominant(rest)[0] if len(rest) > 0.25 * len(inks) else None
        if rim and sum(min(_dist(c, fg), _dist(c, rim), _dist(c, base)) < 45 for c in inner) < 0.7 * len(inner):
            rim = None  # ألوان كثيرة: رسم خلف النص لا حد حوله
        if rim:
            fill = _which_ink(at, fg, rim, base)
            sure = bool(fill)
            if fill == rim or not fill and sum(rim) > sum(fg):  # لا دليل: الحد والظل أغمق من الحروف غالباً
                fg, rim = rim, fg  # لون الحروف لا حدها، ولو كان أكثر منها
    if fg and not rim and share >= 0.3:
        fg = _unfringe(d, fg, base)
    panel = _shadow(at, inner, fg, pad) if fg else None
    if panel:
        base = panel[h // 2]
    ink = 0.6 * _dist(fg, base) if fg else 0
    grid = []
    for j in range(rows):
        band = at[pad + j * (h - 2 * pad) // rows:pad + (j + 1) * (h - 2 * pad) // rows]
        line = []
        for k in range(cols):
            seg = [c for r in band for c in r[k * w // cols:(k + 1) * w // cols]]
            free = sorted((c for c in seg if (not fg or _dist(c, fg) > ink) and (
                not rim or _dist(c, rim) > _dist(c, base))), key=sum)
            line.append(free[len(free) // 2] if len(free) * 6 >= len(seg) else None)  # خلية كلها حبر: من جيرانها
        grid.append(line)
    for j in range(rows):
        for k in range(cols):
            if grid[j][k] is None:
                near = sorted((abs(j - y) * 2 + abs(k - x), y, x) for y in range(rows) for x in range(cols)
                              if grid[y][x] is not None)
                line = near and grid[near[0][1]][near[0][2]]
                grid[j][k] = line or base
    if panel:
        for j in range(rows):
            band = panel[pad + j * (h - 2 * pad) // rows:pad + (j + 1) * (h - 2 * pad) // rows]
            grid[j] = [tuple(sum(c[i] for c in band) // len(band) for i in range(3))] * cols
    elif min(busy) < 6:  # ظل حرف نازل في الهامش يلطّخ خلية أو اثنتين: وسيط جيرانها، والتدرّج يبقى
        side = [sorted(side[r + max(0, k - 2):r + min(cols, k + 3)], key=sum)[(min(cols, k + 3) - max(0, k - 2)) // 2]
                for r in (0, cols) for k in range(cols)]
    if panel:
        pass
    elif min(busy) < 6:  # خلفية ناعمة: ما فوق النص وتحته أصدق من الفراغ الضيق بين حروف سميكة
        for j in range(rows):
            t = (j + 0.5) / rows
            for k in range(cols):
                a, b = side[k], side[cols + k]
                if share > 0.3 and min(_dist(a, base), _dist(b, base)) > 12 and (sum(a) > sum(base)) == (sum(b) > sum(base)):
                    if _dist(grid[j][k], base) > 30:  # فوق النص وتحته تظليل حافة الزر، لا لون وسطه
                        grid[j][k] = base
                elif max(_dist(a, base), _dist(b, base)) < 60:
                    grid[j][k] = tuple(int(x + (y - x) * t) for x, y in zip(a, b))
                elif _dist(grid[j][k], base) > 60 and share > 0.45:
                    grid[j][k] = base
    elif share > 0.35 and max(sum(_dist(c, base) < 12 for c in side[r:r + cols]) for r in (0, cols)) >= 0.7 * cols:
        # لوحة بلون واحد يمس هامشها إطار: ظل الحروف داخلها ليس من الخلفية
        for j in range(rows):
            for k in range(cols):
                ref = min(side[k], side[cols + k], key=lambda c: _dist(c, base))
                if _dist(ref, base) < 30 and 12 < _dist(grid[j][k], ref) < 120:
                    grid[j][k] = ref
    if not panel and min(busy) < 14:  # حد حروف من لون بين الحبر واللوحة: الخلية من بكسلات اللوحة التي فيها
        for j in range(rows):
            band = at[pad + j * (h - 2 * pad) // rows:pad + (j + 1) * (h - 2 * pad) // rows]
            near = sorted((c for r in band for c in r if _dist(c, base) < 30), key=sum)
            if len(near) < 0.12 * len(band) * w:
                continue
            ref = near[len(near) // 2]
            for k in range(cols):
                own = sorted((c for r in band for c in r[k * w // cols:(k + 1) * w // cols] if _dist(c, ref) < 14), key=sum)
                if _dist(grid[j][k], ref) >= 14 and len(own) * 8 >= len(band) * (w // cols):
                    grid[j][k] = own[len(own) // 2]
    flat = sorted((c for line in grid for c in line), key=sum)
    mid = flat[len(flat) // 2]
    if fg is None or contrast(fg, mid) < 2.0:  # اللعبة نفسها تعرضه بهذا اللون: لا يُغيَّر إلا إن كان باهتاً حقاً
        fg = readable(fg, flat)
    end = 0 if _lum(fg) > _lum(mean) else 255
    box = base
    for t in (0.45, 0.6, 0.75) if min(busy) >= 6 else ():  # لون الرسم نفسه، أغمق أو أفتح بقدر ما يُقرأ النص فوقه
        box = tuple(int(v + (end - v) * t) for v in mean)
        if contrast(fg, box) >= 4.5:
            break
    return {"bg": grid, "fg": fg, "base": base, "box": box, "busy": min(busy), "rim": rim, "sure": sure, "faint": min(contrast(fg, c) for c in flat) < 3.0}


def ink_rows(px, w, h, pad=0):
    """القارئ يرسم أحياناً مربعاً أطول من سطره فيدخله إطار الزر، ويُظن الإطار جزءاً من خلفية النص. من بكسلات المربع
    وما حوله: (أعلى الحروف، أسفلها، أول صف داخل الإطار، أول صف بعده)، أو None إن لم يكن حول الحروف إطار (المربع سليم). pad: أعمدة الهامش في كل طرف."""
    if w < 8 or h < 12 or len(px) < w * h * 3:
        return None
    rows = [[(px[i], px[i + 1], px[i + 2]) for i in range(y * w * 3, (y + 1) * w * 3, 3)] for y in range(h)]
    mid, side = rows[h * 3 // 10:h * 7 // 10], max(2, w // 40)
    seen = []  # لون اللوحة: من طرفي المربع حيث لا حروف، ثم الأكثر داخله
    for part in ([c for row in mid for c in row[:side]], [c for row in mid for c in row[-side:]],
                 [c for row in rows[h // 6:h * 5 // 6] for c in row]):
        base, share = _dominant(part)
        if share < 0.3 or any(_dist(base, b) < 12 for b in seen):
            continue
        seen.append(base)
        at = _ink_rows(rows, w, h, base, pad)
        if at:
            return at
    return None


def _ink_rows(rows, w, h, base, pad):
    mid, x0, x1 = rows[h * 3 // 10:h * 7 // 10], 0, w
    for x in range(pad):  # إطار الزر من الجانب: أعمدة في الهامش كلها بلون آخر
        if sum(_dist(row[x], base) > 45 for row in mid) > 0.9 * len(mid):
            x0 = x + 1
        if sum(_dist(row[w - 1 - x], base) > 45 for row in mid) > 0.9 * len(mid):
            x1 = w - 1 - x
    rows, w = [row[x0:x1] for row in rows], x1 - x0
    if w < 8:
        return None
    lim, far = max(1, w // 10), []
    for row in rows:
        ink = [_dist(c, base) > 45 for c in row]
        full = sum(ink) / float(w)
        if full <= 0.93:  # زاوية إطار مشطوفة أو مدوّرة تدخل من طرف الصف: ليست حروفاً
            for line in (ink, ink[::-1]):
                x = next((x for x in range(min(pad, lim)) if line[x]), None)
                while x is not None and x < pad + lim and any(line[x:x + 2]):
                    x += 1
                full -= sum(line[:x or 0]) / float(w)
        far.append(full)
    ends = []
    for step in (-1, 1):  # من وسط السطر إلى الخارج: آخر صف فيه حروف، ثم أول صف كله من لون آخر (الإطار)
        ink, y = h // 2, h // 2
        while 0 <= y < h and far[y] <= 0.93:
            if far[y] >= 0.02:
                if abs(y - ink) > max(2, h // 10) and min(far[ink + step:y] if step > 0 else far[y + 1:ink]) <= 0.004:
                    break  # بعد فراغ: سطر آخر أو زاوية إطار (ذيل y وحده بينهما ليس فراغاً)
                ink = y
            y += step
        while abs(y - ink) > 2 and 0 <= ink + step < h and far[ink + step] > 0.004:
            ink += step  # ذيل حرف واحد في سطر طويل
        ends.append((ink, y))
    (top, a), (low, b) = ends
    if a < 0 and b >= h or low - top < h // 6 or a > h // 3 or b < h * 2 // 3:
        return None
    if (a < 0 or top - a < 2) and (b >= h or b - low < 2):
        return None  # لا فراغ بلون اللوحة بين الحروف وما ظُن إطاراً، من أي جهة
    return top, low + 1, a + 1, b


def _under_rim(rows, inner, rim):
    """حد حروف سميك يغطي من المربع أكثر مما بقي من لون الزر، فيُظن هو الخلفية. الزر لون ثالث يظهر بين الحروف في الصفوف
    الوسطى ولا يلمس الحروف نفسها: بينه وبينها الحد دائماً. يعيد لون الزر أو None."""
    rest = [c for c in inner if _dist(c, rim) >= 40]
    if len(rest) < 0.3 * len(inner):
        return None
    a, _n = _dominant(rest)
    b, _n = _dominant([c for c in rest if _dist(c, a) >= 40])
    if not b or _dist(a, b) < 60:
        return None
    ink, panel = (a, b) if _dist(a, rim) > _dist(b, rim) else (b, a)
    if _dist(ink, rim) < 100 or sum(_dist(c, panel) < 25 for c in inner) < 0.15 * len(inner):
        return None
    half = len(rows[0]) // 2
    for c in (ink, panel):  # قيمة بلون غير لون اسمها («النوع: بيد واحدة»): كل لون في نصف، وليس أحدهما لوحة
        n = [sum(_dist(v, c) < 40 for row in rows for v in part(row)) for part in (lambda q: q[:half], lambda q: q[half:])]
        if min(n) < 0.3 * max(n):
            return None
    pairs, mid = {}, rows[len(rows) // 4:len(rows) - len(rows) // 4]
    for row in mid:
        last = None
        for c in row:
            d, k = min((_dist(c, ink), "i"), (_dist(c, rim), "r"), (_dist(c, panel), "p"))
            if d >= 30:
                continue
            if last and last != k:
                k2 = "".join(sorted(last + k))
                pairs[k2] = pairs.get(k2, 0) + 1
            last = k
    out, on = pairs.get("pr", 0), pairs.get("ir", 0)
    return panel if out >= 4 * len(mid) and on >= 4 * len(mid) and pairs.get("ip", 0) < 0.15 * out else None


def _which_ink(at, a, b, base):
    """لونان في النص، أحدهما حد الآخر أو ظله: أيهما لون الحروف؟ الحد يلف الحروف من كل جهة فلا تلمس الخلفية إلا قليلاً،
    والظل من جهة واحدة تحتها."""
    ways = []
    for lines in (zip(*at), at):  # الأعمدة ثم الصفوف
        seen = {}
        for line in lines:
            last = None
            for c in line:
                d, k = min((_dist(c, a), "a"), (_dist(c, b), "b"), (_dist(c, base), "-"))
                if d >= 40:
                    continue  # حافة ممزوجة
                if last and last != k:
                    seen[last + k] = seen.get(last + k, 0) + 1
                last = k
        n = lambda *ks: sum(seen.get(k, 0) for k in ks)  # noqa: E731
        ways.append((n("a-", "-a"), n("b-", "-b"), n("ab"), n("ba")))
    out_a, out_b, ab, ba = ways[0]
    if ab + ba < 6:
        return None
    for few in (0.2, 0.4):  # أحدهما لا يكاد يلمس الخلفية: يلفه الآخر
        for u, v, m, n in ways:
            if min(u, v) < 0.25 * (m + n) and min(u, v) < few * max(u, v) and min(m, n) >= 0.6 * max(m, n):
                return a if u < v else b
        if min(ab, ba) < 0.5 * max(ab, ba):  # ظل تحت الحروف فقط
            return a if ab > ba else b
    u, v, m, n = [x + y for x, y in zip(*ways)]
    if min(u, v) < 0.45 * max(u, v) and min(m, n) >= 0.7 * max(m, n):
        return a if u < v else b
    if min(out_a, out_b) < 0.25 * (ab + ba) and min(out_a, out_b) < 0.4 * max(out_a, out_b):
        return a if out_a < out_b else b
    if min(ab, ba) < 0.6 * max(ab, ba):
        return a if ab > ba else b
    return None


def _unfringe(d, fg, base):
    """حروف ويندوز (ClearType) الرفيعة: حافة كل حرف حمراء أو زرقاء، ولون الحرف الصافي قليل بينها. كل قناة تبلغ قيمتها
    الصحيحة في بكسلات غير الأخرى، فيُؤخذ اللون من أبعد قيم كل قناة. d: [(البعد عن الخلفية، اللون)]. يعيد fg كما هو إن لم تكن كذلك."""
    inks = [c for x, c in d if x >= 50]
    if sum(_dist(c, fg) < 12 for c in inks) > 0.25 * len(inks):
        return fg  # لون صافٍ يغلب
    far = []
    for i in range(3):
        up = sum(c[i] - base[i] for c in inks) >= 0
        v = sorted((c[i] for c in inks), reverse=up)
        far.append(v[len(v) // 10] if v else base[i])
    if min(abs(far[0] - base[0]), abs(far[2] - base[2])) < 40:
        return fg
    lean = [(c[0] - base[0]) / float(far[0] - base[0]) - (c[2] - base[2]) / float(far[2] - base[2]) for c in inks]
    if min(sum(v > 0.25 for v in lean), sum(v < -0.25 for v in lean)) < 0.12 * len(lean):
        return fg
    if sum(_dist(c, far) < 45 for c in inks) < 0.04 * len(inks):
        return fg  # لا بكسل بهذا اللون: لونان (حروف وحدّها) لا حواف ملوّنة
    return tuple(far)


def _shadow(at, inner, fg, pad):
    """ظل حروف قريب من لون اللوحة (زر رمادي وظل أغمق منه بقليل) يغطي أكثر مما يبقى من اللوحة بين الحروف، فيُظن هو
    الخلفية. يعيد لون اللوحة لكل صف من طرف النص حيث لا حروف، أو None إن لم يكن هناك ظل كهذا."""
    h, w = len(at), len(at[0])
    best = (0, None)
    for x in (0, w - 2):
        col = [tuple((a + b) // 2 for a, b in zip(at[y][x], at[y][x + 1])) for y in range(h)]
        n = sum(_dist(c, col[y]) < 10 for y in range(pad, h - pad) for c in at[y])
        best = max(best, (n, col), key=lambda b: b[0])
    n, col = best
    if n < 0.12 * len(inner) or any(_dist(col[y], col[y + 1]) > 24 for y in range(pad, h - pad - 1)):
        return None
    far = 0.6 * _dist(fg, col[h // 2])
    rest = [c for y in range(pad, h - pad) for c in at[y] if _dist(c, col[y]) >= 14 and _dist(c, fg) > far]
    dark, _share = _dominant(rest)
    if not dark or (sum(dark) < sum(col[h // 2])) == (sum(fg) < sum(col[h // 2])):
        return None
    k = sum(_dist(c, dark) < 14 for c in rest)
    letters = sum(_dist(c, fg) <= far for c in inner)
    return col if k > 0.1 * len(inner) and k > 0.5 * len(rest) and n + k + letters > 0.6 * len(inner) else None


def field_ink(px, w, h, text, k):
    """«الفئة:» بيضاء وقيمتها صفراء في السطر نفسه: (لون الاسم، لون القيمة)، أو None إن كانا لوناً واحداً. k من text_look."""
    m = _FIELD_RX.match(text)
    if not m or k["fg"] is None:
        return None
    full = float(sum(map(_advance, text)))
    at = int(w * sum(map(_advance, text[:m.end()])) / full)
    far = [sorted(_dist(px[(y * w + x) * 3:(y * w + x) * 3 + 3], k["base"]) for y in range(h // 5, h * 4 // 5))[-2] for x in range(w)]
    inked = [x for x in range(w) if far[x] > max(50, 0.4 * max(far))]  # لا ما يظهر باهتاً بجانبه من خلف النافذة
    words = inked and _word_gaps(far[inked[0]:inked[-1] + 1], max(far), text, 1)
    a, b = words[m.group(0).count(" ")] if words else (0, 0)
    a, b = a + inked[0] if words else 0, b + inked[0] if words else 0
    if abs((a + b) / 2.0 - at) > 0.2 * w:  # جوف حرف واسع (D) لا المسافة: الباهت من خلف النافذة ملأها
        a, b = at - max(1, h // 6), at + max(1, h // 6)
    out = []
    for a, b in ((0, a), (b, w)):
        part = [tuple(px[i:i + 3]) for y in range(h // 5, h * 4 // 5) for i in range((y * w + max(0, a)) * 3, (y * w + b) * 3, 3)]
        far = [(_dist(c, k["base"]), c) for c in part]
        top = max([d for d, _c in far] or [0])
        ink = _dominant([c for d, c in far if d > 0.75 * top])[0] if top > 100 else None
        if not ink or k.get("rim") and _dist(ink, k["rim"]) < 40:
            return None
        out.append(ink)
    return tuple(out) if _dist(*out) >= 60 and min(contrast(c, k["base"]) for c in out) >= 3 else None


def corner_depth(px, w, h, pad, bg, left):
    """كم عموداً تدخل زاوية الإطار (مشطوفة أو مدوّرة) من طرف منطقة النص الأيسر أو الأيمن: لون آخر متصل بالطرف.
    px: شريط ضيق عند ذلك الطرف بلا تصغير، وbg من text_look."""
    deep = 0
    for y in range(h):
        base = bg[min(len(bg) - 1, max(0, (y - pad) * len(bg) // max(1, h - 2 * pad)))][0 if left else -1]
        for x in range(w + 1):
            i = (y * w + (x if left else w - 1 - x)) * 3
            if x == w or _dist(px[i:i + 3], base) <= 45:
                break
        deep = max(deep, x)
    return deep


def free_run(px, n, m, base, near=30):
    """كم خلية متتالية من البداية بلون الخلفية نفسه (تدرّج ناعم مسموح) قبل إطار أو رسم أو نص آخر.
    px: بكسلات RGB، n خلية مرتبة من طرف النص إلى الخارج، في كل خلية m عيّنة."""
    last = [base] * m
    for i in range(n):
        now = [tuple(px[(i * m + j) * 3:(i * m + j) * 3 + 3]) for j in range(m)]
        if any(_dist(a, b) > near or _dist(a, base) > 3 * near for a, b in zip(now, last)):
            return i
        last = now
    return n


def agree_inks(paras):
    """نصوص بلونين متبادلين على لوحة واحدة (أبيض حده أسود، وبجانبه أسود حده أبيض): أسلوب واحد قُرئ مرة مقلوباً.
    لونها لون من عُرف حده يقيناً، وإلا لون الأكثر."""
    ks = [p["look"] for p in paras if p.get("look") and p["look"].get("rim")]
    for i, k in enumerate(ks):
        twins = [o for o in ks[i:] if _dist(o["base"], k["base"]) < 25 and (
            max(_dist(o["fg"], k["fg"]), _dist(o["rim"], k["rim"])) < 40 or max(_dist(o["fg"], k["rim"]), _dist(o["rim"], k["fg"])) < 40)]
        votes = [o["fg"] for o in twins if o.get("sure")] or [o["fg"] for o in twins]
        fg = max(votes, key=lambda c: (sum(_dist(c, v) < 40 for v in votes), contrast(c, k["base"])))
        for o in twins:
            if _dist(o["fg"], fg) >= 40:
                o["fg"], o["rim"] = o["rim"], o["fg"]
                o["faint"] = min(contrast(o["fg"], c) for ln in o["bg"] for c in ln) < 3.0
            o["sure"] = True


def clamp_rooms(paras):
    """الفراغ حول كل نص ينتهي في منتصف ما بينه وبين النص الذي بجانبه، ولو كانت خلفيتهما واحدة (شاشة بعمودين)."""
    for p in paras:
        k = p.get("look")
        if not k:
            continue
        left, right, up, down = k["room"]
        for q in paras:
            if q is p or q["y"] >= p["y"] + p["h"] + min(down, p["lh"]) or q["y"] + q["h"] <= p["y"] - 0.2 * p["lh"]:
                continue
            gap = 0.25 * min(p["lh"], q["lh"])
            if q["x"] >= p["x"] + p["w"]:
                right = min(right, max(0.0, (q["x"] - p["x"] - p["w"]) / 2.0 - gap))
            elif q["x"] + q["w"] <= p["x"]:
                left = min(left, max(0.0, (p["x"] - q["x"] - q["w"]) / 2.0 - gap))
        k["room"] = (left, right, up, down)


def look_moved(a, b, far=18):
    """الخلفية نفسها تغيّرت خلف نص ثابت؟ (لعبة تتحرك وراءه)."""
    if not a or not b:
        return False
    ds = [_dist(x, y) for p, q in zip(a["bg"], b["bg"]) for x, y in zip(p, q)]
    return sum(ds) / float(len(ds)) > far


def readable(fg, bgs, need=3.0):
    """لون النص نفسه إن كان مقروءاً، وإلا يُغمَّق أو يُفتَّح بأقل قدر مع بقاء صبغته: أصفر الخيار المحدد فوق الأبيض
    يصير ذهبياً غامقاً لا أسود، فيبقى التحديد ظاهراً."""
    if fg is not None:
        for t in range(0, 9):
            for end in ((0, 0, 0), (255, 255, 255)):
                c = tuple(int(round(a + (b - a) * t / 10.0)) for a, b in zip(fg, end))
                if min(contrast(c, b) for b in bgs) >= need:
                    return c
    return max(((255, 255, 255), (16, 16, 20)), key=lambda t: min(contrast(t, c) for c in bgs))


def leading_icon(px, w, h):
    """أيقونة ملتصقة ببداية السطر (يد المؤشر في القوائم) قرأها OCR كحروف: «LP Load Game».
    px: بكسلات RGB لبداية السطر بهامش حوله. الأيقونة قطعة واحدة أطول من الحروف التي بعدها وأعرض من حرف.
    يعيد (نهاية الأيقونة x، أعلى النص y، أسفله y) أو None."""
    if w < 12 or h < 12 or len(px) < w * h * 3:
        return None
    at = [(px[i], px[i + 1], px[i + 2]) for i in range(0, w * h * 3, 3)]
    base = _dominant(at)[0]
    ink = [_dist(c, base) > 60 for c in at]
    seen = bytearray(w * h)
    parts = []
    for s in range(w * h):
        if not ink[s] or seen[s]:
            continue
        seen[s] = 1
        todo, x0, x1, y0, y1 = [s], w, 0, h, 0
        while todo:
            i = todo.pop()
            y, x = divmod(i, w)
            x0, x1, y0, y1 = min(x0, x), max(x1, x), min(y0, y), max(y1, y)
            for yy in range(max(0, y - 1), min(h, y + 2)):
                for xx in range(max(0, x - 1), min(w, x + 2)):
                    j = yy * w + xx
                    if ink[j] and not seen[j]:
                        seen[j] = 1
                        todo.append(j)
        parts.append((x0, x1, y0, y1))
    parts = [p for p in parts if p[1] - p[0] >= 2 or p[3] - p[2] >= 2]  # نقاط متفرقة
    if len(parts) < 3:
        return None
    ic = min(parts, key=lambda p: p[0])
    # السطر نفسه فقط (لا السطر الذي تحته في القائمة)، وقطع الأيقونة المنفصلة (طرف الإصبع) منها
    parts = [p for p in parts if ic[2] <= (p[2] + p[3]) / 2.0 <= ic[3]]
    end = max(p[1] for p in parts if p[0] <= ic[1] + 1 and p[1] - ic[1] <= 3)
    ic = (ic[0], end, ic[2], ic[3])
    rest = [p for p in parts if p[0] > end]
    if len(rest) < 2:
        return None
    top, bot = min(p[2] for p in rest), max(p[3] for p in rest)
    iw, ih, th = ic[1] - ic[0] + 1, ic[3] - ic[2] + 1, bot - top + 1
    if ih >= 1.3 * th and th <= iw <= 5 * th and ic[1] < 0.75 * w:
        return ic[1], top, bot
    return None


def strip_icon_text(s):
    """يحذف ما قُرئ من الأيقونة: كلمة أولى من 4 رموز أو أقل، إن بقي بعدها نص."""
    first, _sp, rest = (s or "").partition(" ")
    return rest.strip() if len(first) <= 4 and ocr_worth(rest) else s


def is_logo(p, paras, img_h):
    """عنوان مرسوم (شعار اللعبة) لا نص واجهة: ترجمته تغطي الرسم وقراءته خاطئة غالباً."""
    if p["lh"] > 0.12 * img_h:
        return True
    rest = sorted(q["lh"] for q in paras if q is not p)
    return bool(rest) and p["lh"] > 0.07 * img_h and p["lh"] > 2.2 * rest[len(rest) // 2]


def _is_sentence(it):
    """جملة (حوار أو وصف) لا عنصر قائمة."""
    t = it[6].rstrip()
    return it[5] > 1 or len(t) >= 40 or (len(t.split()) >= 3 and t.endswith((".", "!", "?", "؟", "…", "»", '"')))


def _walled(a, b):
    """بين a وb التي تحته إطار أو فراغ من لون آخر: زران أو لوحتان، لا نص واحد. الفراغان لا يصلان أحدهما بالآخر."""
    p, q = a[7], b[7]
    if not p or not q or "room" not in p or "room" not in q:
        return False
    gap = b[1] - a[1] - a[3]
    noisy = [k.get("busy", 0) > 14 for k in (p, q)]
    if any(noisy):  # مربع أحدهما يمس إطاره: يكفي أن تنتهي لوحة الآخر قريباً منه
        return not all(noisy) and gap > 0.5 * max(a[4], b[4]) and (q["room"][2] if noisy[0] else p["room"][3]) < 0.4 * gap
    return gap > 0.5 * max(a[4], b[4]) and p["room"][3] + q["room"][2] < 0.75 * gap


def _same_panel(a, b):
    """لوحتاهما بالحافتين نفسيهما (أزرار متراصة)، لا اسم في لوحة صغيرة فوق لوحة الحوار."""
    ends = [(it[0] - it[7]["room"][0], it[0] + it[2] + it[7]["room"][1]) for it in (a, b)]
    return max(abs(ends[0][k] - ends[1][k]) for k in (0, 1)) < max(a[4], b[4])


def screen_groups(items):
    """النصوص التي تُعرض كأنها قطعة واحدة: [(النوع، [أرقام العناصر من الأعلى])]، وكل عنصر في مجموعة واحدة.
      talk    جمل متتالية بحافة يسار واحدة، وفوقها اسم المتكلم إن كان على الخلفية نفسها
      left    قائمة بحافة يسار واحدة        center  قائمة حول محور واحد
      row     عناصر في صف واحد              one     نص وحده"""
    order = sorted(range(len(items)), key=lambda i: (items[i][1], items[i][0]))

    def rel(a, b, gap):
        """b تحت a مباشرة: أي حافة تجمعهما؟"""
        ax, ay, aw, ah, alh = items[a][:5]
        x, y, w, _h, lh = items[b][:5]
        m = max(lh, alh)
        if min(lh, alh) <= 0.6 * m or not -0.3 * m <= y - (ay + ah) < gap * m:
            return set()
        return {k for k, d in (("left", x - ax), ("center", x + w / 2.0 - ax - aw / 2.0)) if abs(d) < 0.5 * m}

    wall = lambda a, b: _walled(items[a], items[b])  # noqa: E731

    def chains(idx, gap, ok):
        out = []
        for i in idx:
            near = [(g[0] & rel(g[1][-1], i, gap), g) for g in out if ok(g[1][-1], i)]
            near = [(c, g) for c, g in near if c]
            if near:  # من يشاركه حافته أولاً (ما بجانبه في الصف فوقه قد يصادف وسطه)، ثم الأقرب فوقه
                common, g = min(near, key=lambda n: ("left" not in n[0], -items[n[1][1][-1]][1] - items[n[1][1][-1]][3]))
                g[0] = common
                g[1].append(i)
            else:
                out.append([{"left", "center"}, [i]])
        return out

    lines = {i for i in order if _is_sentence(items[i])}
    talk = [g[1] for g in chains([i for i in order if i in lines], 1.5, lambda a, b: not wall(a, b))]
    alone = {g[0] for g in talk if len(g) == 1}  # جملة وحدها في لوحتها قد تكون زراً في قائمة خيارات
    menus = [g for g in chains([i for i in order if i not in lines or i in alone], 2.5, lambda a, b: (
        not lines & {a, b} or wall(a, b) and _same_panel(items[a], items[b]))) if len(g[1]) > 1]
    talk = [g for g in talk if not any(g[0] in m[1] for m in menus)]
    short = [i for i in order if i not in lines]
    left = [i for i in short if not any(i in g[1] for g in menus)]
    out = []
    for g in talk:
        first, name = items[g[0]], None
        for i in left:  # اسم المتكلم: سطر قصير واحد فوق الجملة، لا قائمة ولا لوحة بلون آخر
            x, y, _w, h, lh = items[i][:5]
            a, b = items[i][7], first[7]
            if re.match(r"[^:]{1,40}:\s*\S", items[i][6]):  # «الكمية: 5» حقل لا متكلم
                continue
            if -0.3 * lh <= first[1] - (y + h) < 1.5 * lh and abs(x - first[0]) < 2 * lh and \
                    (not a or not b or _dist(a["base"], b["base"]) < 30) and not wall(i, g[0]):
                name = i
        if name is not None:
            left.remove(name)
            g.insert(0, name)
        out.append(("talk", g))
    for kinds, g in menus:
        looks = [items[i][7] for i in g]
        mid = "center" in kinds and all(k and "room" in k and abs(k["room"][0] - k["room"][1]) < items[i][4] for i, k in zip(g, looks))
        out.append(("center" if mid or "left" not in kinds else "left", g))  # في وسط أزرارها، ولو تساوت أطوالها
    while left:
        i = left.pop(0)
        x, y, w, h, lh = items[i][:5]
        row = [k for k in left if abs(items[k][1] + items[k][3] / 2.0 - y - h / 2.0) < 0.5 * lh
               and min(lh, items[k][4]) > 0.6 * max(lh, items[k][4])]
        left = [k for k in left if k not in row]
        out.append(("row" if row else "one", [i] + row))
    return out


def screen_norm(s):
    """مفتاح الذاكرة: يتجاهل حالة الحروف والترقيم والمسافات (OCR يختلف قليلاً بين لقطة وأخرى)."""
    return re.sub(r"[\W_]+", " ", (s or "").lower(), flags=re.UNICODE).strip()


def _continues(prev, nxt):
    """السطر التالي تكملة لجملة السطر السابق؟ (نص التفّ) أم عنصر مستقل (قائمة: New Game / Options)."""
    a, b = (prev or "").strip(), (nxt or "").strip()
    if not a or not b:
        return False
    if b[0].islower() or a.endswith(("-", ",", "،", "、")):
        return True
    if _FIELD_RX.match(b):  # حقل جديد («الفئة: سلاح») أو متكلم جديد
        return False
    fields = _FIELD_RX.findall(a)
    if len(fields) > 1 or fields and _FIELD_RX.match(a) and len(a.split(":", 1)[1].split()) <= 3:
        return False  # سطر حقول في متجر أو جدول صفات: ليس جملة تلتف
    if a.endswith((".", "!", "?", ":", "…", "。", "！", "？", '"', "」")) and not a.endswith(("...", "…")):
        return False
    if len(a.split()) >= 4:
        return True
    return " " not in a and len(a) >= 12 and not a.isascii()  # الصينية/اليابانية بلا مسافات


_NO_SPACE = r"[\u3000-\u30ff\u3400-\u9fff\uff00-\uffef]"


def _join_text(a, b):
    """نصان متتاليان من جملة واحدة. اليابانية والصينية بلا مسافات: المسافة وسط الكلمة تفسد ترجمتها."""
    return a + ("" if re.match(_NO_SPACE, a[-1:]) and re.match(_NO_SPACE, b[:1]) else " ") + b


def _join_row(ls):
    """سطر واحد قرأه القارئ قطعاً متجاورة: قطعة واحدة، وإلا تُرجم وسط الجملة وحده وكُتب فوقها."""
    out = []
    for ln in sorted((dict(l) for l in ls), key=lambda l: l["x"]):
        for p in out:
            lh = min(p["h"], ln["h"])
            if abs(p["y"] + p["h"] / 2.0 - ln["y"] - ln["h"] / 2.0) < 0.3 * lh and lh > 0.7 * max(p["h"], ln["h"]) \
                    and -0.3 * lh < ln["x"] - p["x"] - p["w"] < 0.6 * lh:
                y2 = max(p["y"] + p["h"], ln["y"] + ln["h"])
                p["y"] = min(p["y"], ln["y"])
                p["w"], p["h"] = ln["x"] + ln["w"] - p["x"], y2 - p["y"]
                p["text"] = _join_text(p["text"].strip(), ln["text"].strip())
                break
        else:
            out.append(ln)
    return out


def _advance(c):
    """عرض الحرف تقريباً بالنسبة لغيره في خطوط الألعاب: يكفي لمعرفة أي فراغ في الصورة هو الفراغ المطلوب."""
    return 0.45 if c in " .,:;'’!|iIlj" else 0.65 if c in "()[]-tfr1" else 1.5 if c in "mwMW" else 1.25 if c.isupper() else 1.0


def _gaps_in(far, limit):
    """الفراغات بين الحروف: [(بدايته، نهايته)] من أوضح ما في كل عمود."""
    out, run = [], None
    for x, v in enumerate(far):
        if v <= limit:
            run = x if run is None else run
        elif run is not None:
            if run:
                out.append((run, x))
            run = None
    return out


def _word_gaps(far, peak, text, least):
    """فراغ كل مسافة في النص، مرتبة، أو None إن لم تتميز عن الفراغ بين الحروف. الحد المنخفض أدق (رقم 1 حوله فراغ واسع)،
    والمرتفع حين يكون خلف النص نص باهت."""
    n = text.count(" ")
    for limit in (0.12, 0.4):
        gaps = sorted(_gaps_in(far, limit * peak), key=lambda g: g[0] - g[1])
        if n and len(gaps) >= n and gaps[n - 1][1] - gaps[n - 1][0] >= least and (
                len(gaps) == n or limit == 0.4 or gaps[n - 1][1] - gaps[n - 1][0] > gaps[n][1] - gaps[n][0]):
            return sorted(gaps[:n])
    return None


def line_tone(px, w, h):
    """كم يبعد حبر السطر عن خلفيته: نص خلف نافذة شبه شفافة أبهت بكثير من نص النافذة."""
    a, b = h // 5, h - h // 5  # بلا أعلاه وأسفله: قد يمسهما إطار أو سطر مجاور
    far = _columns(px[a * w * 3:b * w * 3], w, b - a)
    return sorted(far)[len(far) * 9 // 10]


def _columns(px, w, h):
    """أوضح ما في كل عمود من السطر."""
    at = [(px[i], px[i + 1], px[i + 2]) for i in range(0, w * h * 3, 3)]
    base = _dominant(at)[0]
    return [sorted(_dist(at[y * w + x], base) for y in range(h))[-2] for x in range(w)]


def cut_line(ln, px, w, h):
    """سطر واحد عند القارئ وهو في اللعبة أكثر من نص: «Quantity: 2 Price: 13 Discount: 3» حقول متجاورة، و«3medium» رقم التصق
    به ما يظهر باهتاً من خلف النافذة. يُقطع عند الفراغ الحقيقي في الصورة. px: بكسلات مربعه بمقاس w×h."""
    text = " ".join(ln["text"].split())
    if len(px) < w * h * 3 or w < 32:
        return [ln]
    far = _columns(px, w, h)
    peak = sorted(far)[len(far) * 9 // 10]
    if peak < 90:
        return [ln]
    strong = [i for i, v in enumerate(far) if v > 0.4 * peak]
    x0, x1, end = strong[0], strong[-1] + 1, len(text)
    if w - x1 > 0.8 * h and sum(v > 0.12 * peak for v in far[x1:]) > 0.3 * (w - x1):  # ما بعده باهت كله
        spots = [m.start() for m in re.finditer(r"(?<=[\d.!?)\s/,])(?=[A-Za-z])", text)]
        full = float(sum(map(_advance, text)))
        want = [(abs(sum(map(_advance, text[:i])) / full - x1 / float(w)) * w, i) for i in spots]
        if want and min(want)[0] < 2.0 * h:
            end = min(want)[1]
    if end == len(text):
        x1 = min(w, int(x1 + 0.2 * h))
    body = re.sub(r"(?<=\d)[\s/,|]+$", "", text[:end]).rstrip()
    marks = field_starts(body)
    if end == len(text) and not marks:
        return [ln]
    gaps = [(a + x0, b + x0) for a, b in _gaps_in(far[x0:x1], 0.4 * peak)]
    full, cuts, prev = float(sum(map(_advance, body))), [], x0
    words = _word_gaps(far[x0:x1], peak, body, 0.08 * h)
    words = words and [(a + x0, b + x0) for a, b in words]
    for i in marks:
        if words:
            cuts.append(words[body[:i].count(" ") - 1])
            continue
        want = x0 + (x1 - x0) * sum(map(_advance, body[:i])) / full
        near = [g for g in gaps if g[0] > prev and g[1] - g[0] >= 0.1 * h and abs((g[0] + g[1]) / 2.0 - want) < 1.5 * h]
        if not near:
            return [ln]
        cuts.append(max(near, key=lambda g: 2.0 * (g[1] - g[0]) - abs((g[0] + g[1]) / 2.0 - want)))
        prev = cuts[-1][1]
    cuts = [((a + b) / 2.0,) * 2 for a, b in cuts]  # الحقلان متلاصقان عند وسط الفراغ: لا يبقى بينهما من الأصل شيء
    k, out = ln["w"] / float(w), []
    for i, j, a, b in zip([0] + marks, marks + [len(body)], [0 if x0 < h else x0] + [g[1] for g in cuts], [g[0] for g in cuts] + [x1]):
        t = body[i:j].strip()
        m = re.match(r"([A-Z][A-Za-z' ]+) (\d+)$", t)
        if marks and m and known_ui(m.group(1)):  # نقطتان لم تُقرآ: «Quantity 2»
            t = "%s: %s" % m.groups()
        if marks and t.endswith(":"):  # قيمته على الشاشة ولم تُقرأ: يبقى الحقل كما هو
            continue
        out.append(dict(ln, text=t, x=ln["x"] + a * k, w=(b - a) * k, cut=True))
    rest = text[end:].strip()
    if " " in rest:  # كلمة وحدها بقية جملة تغطيها النافذة: لا معنى لترجمتها
        out.append(dict(ln, text=rest, x=ln["x"] + x1 * k, w=(w - x1) * k))
    return out


def field_starts(text):
    """أماكن بداية الحقل الثاني وما بعده في «Quantity: 2 Price: 13 Discount: 3»، أو [] إن كان جملة عادية."""
    at = []
    text += " 0" if text.endswith(":") else ""
    for m in _FIELD_RX.finditer(text):
        i, name = m.start(1), m.group(1)
        words = name.split(" ")
        for n in range(1, len(words)):  # «One Handed Price»: القيمة السابقة التصقت باسم الحقل
            if known_ui(" ".join(words[n:])) and not known_ui(name):
                i = m.end(1) - len(" ".join(words[n:]))
                break
        at.append(i)
    at = [i for i in at if i > 0]
    parts = [text[a:b].strip() for a, b in zip([0] + at, at + [len(text)])]
    if not at or any(not p or len(p.split(":", 1)[-1].split()) > 4 or re.search(r"[!?…]", p) for p in parts):
        return []
    return at


def may_cut(text):
    """هل يستحق السطر النظر في صورته؟ (سطر حقول، أو رقم ملتصق بكلمة)."""
    return bool(field_starts(" ".join(text.split())) or re.search(r"\d(?:\s?[/,]\s?)?[A-Za-z]{3,}|\d [A-Za-z]{3,}$", text))


def merge_lines(lines, cut=None):
    """يجمع أسطر OCR المتتالية في فقرات (جملة الحوار على سطرين تُترجم كجملة واحدة).
    lines: [{"text","x","y","w","h"}] بإحداثيات الصورة. يعيد الفقرات بالشكل نفسه مع lh (ارتفاع السطر) وn.
    cut(سطر) ← أسطر: يقطع سطراً فيه أكثر من نص بالنظر في الصورة (cut_line)، وcut(سطر، ما فوقه) ← نسبة وضوحه إليه."""
    ls = _join_row(dict(l, text=fix_fields(l["text"])) for l in lines if (l.get("text") or "").strip())
    if cut:
        ls = [q for l in ls for q in (cut(l) if may_cut(l["text"]) else [l])]
    ls.sort(key=lambda l: (l["y"], l["x"]))
    paras = []
    for ln in ls:
        best = None
        for p in paras:
            last = p["_last"]
            lh = max(last["h"], ln["h"])
            gap = ln["y"] - (last["y"] + last["h"])
            if gap < -0.5 * lh or gap > 0.8 * lh:
                continue
            if not _continues(last["text"], ln["text"]):  # عناصر قائمة متتالية لا تُدمج
                continue
            if gap > 0.55 * lh and ln["text"].strip()[0].isupper() and not last["text"].strip().endswith((",", "-")):
                continue  # رسالتان متباعدتان كل منهما تبدأ بحرف كبير (شاشة Loren): ليستا جملة التفّت
            if abs(ln["h"] - last["h"]) > 0.45 * lh:  # خط مختلف الحجم = عنصر آخر
                continue
            ov = min(p["x"] + p["w"], ln["x"] + ln["w"]) - max(p["x"], ln["x"])
            left = abs(ln["x"] - last["x"]) < 1.5 * lh
            mid = abs((ln["x"] + ln["w"] / 2.0) - (last["x"] + last["w"] / 2.0)) < 1.5 * lh
            if ov >= 0.3 * min(p["w"], ln["w"]) or left or mid:
                tone = cut(ln, last) if cut else 1.0
                if 0.5 < tone < 2.0:
                    best = p
                elif tone <= 0.5 and ln["text"].strip()[0].islower():
                    ln = None  # بقية كلمات خلف النافذة تحت سطرها («pen Inventory»): لا معنى لترجمتها
                break
        if ln is None:
            continue
        if best is None:
            paras.append({"x": ln["x"], "y": ln["y"], "w": ln["w"], "h": ln["h"], "lines": [ln], "_last": ln})
            continue
        x2 = max(best["x"] + best["w"], ln["x"] + ln["w"])
        y2 = max(best["y"] + best["h"], ln["y"] + ln["h"])
        best["x"], best["y"] = min(best["x"], ln["x"]), min(best["y"], ln["y"])
        best["w"], best["h"] = x2 - best["x"], y2 - best["y"]
        best["lines"].append(ln)
        best["_last"] = ln
    out = []
    for p in paras:
        txt = ""
        for ln in p["lines"]:
            t = ln["text"].strip()
            if txt.endswith("-") and t[:1].isalpha():
                txt = txt[:-1] + t
            else:
                txt = _join_text(txt, t) if txt else t
        out.append({"text": clean_ocr(txt), "x": p["x"], "y": p["y"], "w": p["w"], "h": p["h"],
                    "lh": sum(l["h"] for l in p["lines"]) / float(len(p["lines"])), "n": len(p["lines"]),
                    "mid": _centred(p["lines"]), "cut": any(l.get("cut") for l in p["lines"])})
    return out


def _centred(ls):
    """أسطر الفقرة حول محور واحد (نص في الوسط) لا من حافة واحدة."""
    lh = max(l["h"] for l in ls)
    c = [l["x"] + l["w"] / 2.0 for l in ls]
    x = [l["x"] for l in ls]
    return len(ls) > 1 and max(c) - min(c) < 0.6 * lh and max(x) - min(x) > 1.0 * lh


# ---------------- Tesseract (لينكس / ستيم دك، واحتياط على ويندوز) ----------------
def parse_tesseract_tsv(tsv, min_conf=45):
    """مخرجات tesseract بصيغة tsv ← أسطر {"text","x","y","w","h","conf"}."""
    rows = {}
    order = []
    for ln in (tsv or "").splitlines()[1:]:
        c = ln.split("\t")
        if len(c) < 12 or c[0] != "5":
            continue
        try:
            conf = float(c[10])
            x, y, w, h = int(c[6]), int(c[7]), int(c[8]), int(c[9])
        except ValueError:
            continue
        word = c[11].strip()
        if not word or conf < 0:
            continue
        k = (c[1], c[2], c[3], c[4])
        if k not in rows:
            rows[k] = []
            order.append(k)
        rows[k].append((x, y, w, h, conf, word))
    out = []
    for k in order:
        ws = [w for w in rows[k] if w[4] >= min_conf * 0.6]  # كلمة ضعيفة داخل سطر قوي تبقى
        if not ws:
            continue
        conf = sum(w[4] for w in ws) / len(ws)
        if conf < min_conf:
            continue
        x1 = min(w[0] for w in ws)
        y1 = min(w[1] for w in ws)
        x2 = max(w[0] + w[2] for w in ws)
        y2 = max(w[1] + w[3] for w in ws)
        out.append({"text": " ".join(w[5] for w in ws), "x": x1, "y": y1, "w": x2 - x1, "h": y2 - y1, "conf": conf})
    return out


def _tess_dir():
    return os.path.join(CACHE_DIR, "tesseract")


def tesseract_binary():
    import shutil
    own = os.path.join(_tess_dir(), "tesseract.AppImage")
    run = os.path.join(_tess_dir(), "squashfs-root", "AppRun")  # النسخة المفكوكة: أسرع بلا FUSE
    cands = [shutil.which("tesseract"), "/opt/homebrew/bin/tesseract", "/usr/local/bin/tesseract", "/usr/bin/tesseract",
             os.path.expanduser("~/.local/bin/tesseract")]
    if os.name == "nt":
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("LOCALAPPDATA", "")):
            if base:
                cands.append(os.path.join(base, "Tesseract-OCR", "tesseract.exe"))
                cands.append(os.path.join(base, "Programs", "Tesseract-OCR", "tesseract.exe"))
    cands += [run, own]
    for c in cands:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def _tess_env(binary):
    env = _sys_bin_env()  # Steam يحمّل مكتبته في كل أداة (LD_PRELOAD) فتملأ رسائلها مكان الخطأ الحقيقي
    env["OMP_THREAD_LIMIT"] = "2"  # لا يأخذ كل المعالج من اللعبة
    if binary and binary.endswith(".AppImage"):
        env["APPIMAGE_EXTRACT_AND_RUN"] = "1"  # بلا FUSE (ستيم دك)
        env["NO_CLEANUP"] = "1"
    return env


def _tess_data_args():
    """ملفات اللغات التي نزّلها البرنامج (--tessdata-dir يغلب أي إعداد داخل AppImage)."""
    td = os.path.join(_tess_dir(), "tessdata")
    try:
        if any(n.endswith(".traineddata") for n in os.listdir(td)):
            return ["--tessdata-dir", td]
    except OSError:
        pass
    return []


def tesseract_langs(binary=None):
    import subprocess
    b = binary or tesseract_binary()
    if not b:
        return set()
    try:
        r = subprocess.run([b, "--list-langs"] + _tess_data_args(), capture_output=True, timeout=60, env=_tess_env(b),
                           creationflags=_NOWIN)
        txt = (r.stdout + r.stderr).decode("utf-8", "replace")
        return set(x.strip() for x in txt.splitlines()[1:] if x.strip() and " " not in x.strip())
    except Exception:  # noqa
        return set()


_TESS_LANG_LOCK = threading.Lock()


def tess_ensure_lang(lang, log=print):
    """ملف لغة القراءة غير موجود؟ ننزّله (tessdata_fast) إلى مجلد البرنامج مع الإنجليزية."""
    with _TESS_LANG_LOCK:  # التجهيز في الخلفية وأول لقطة في الوقت نفسه: تنزيل واحد
        return _tess_ensure_lang(lang, log)


def _tess_ensure_lang(lang, log=print):
    b = tesseract_binary()
    have = tesseract_langs(b)
    if lang in have:
        return True
    td = os.path.join(_tess_dir(), "tessdata")
    os.makedirs(td, exist_ok=True)
    need = [lang] + ([] if os.path.isfile(os.path.join(td, "eng.traineddata")) else ["eng"])
    for lg in dict.fromkeys(need):
        dest = os.path.join(td, lg + ".traineddata")
        if os.path.isfile(dest) and os.path.getsize(dest) > 100000:
            continue
        log("⏳ تنزيل ملف قراءة اللغة %s (مرة واحدة)..." % lg)
        download("https://github.com/tesseract-ocr/tessdata_fast/raw/main/%s.traineddata" % lg, dest, timeout=60)
    return lang in tesseract_langs(b)


_TESS_LOCK = threading.Lock()
TESS_AUTO_RETRY = 6 * 3600


def tesseract_auto_install(log=print):
    """ستيم دك / لينكس: تُثبَّت أداة قراءة الشاشة مع البرنامج تلقائياً في الخلفية (مرة واحدة).
    بلا إنترنت أو عند الفشل: نعيد المحاولة بعد 6 ساعات. يعيد المسار إن ثُبّتت الآن، وإلا None."""
    if not sys.platform.startswith("linux"):
        return None
    have = tesseract_binary()
    if have and "eng" in tesseract_langs(have):
        return None
    mark = os.path.join(_tess_dir(), "auto_install.json")
    try:
        with open(mark, encoding="utf-8") as f:
            st = json.load(f)
    except (OSError, ValueError):
        st = {}
    if time.time() - float(st.get("last") or 0) < TESS_AUTO_RETRY:
        return None
    os.makedirs(_tess_dir(), exist_ok=True)
    st = {"last": time.time(), "fails": int(st.get("fails") or 0)}
    try:
        if have:  # ستيم دك: الأداة موجودة في النظام بلا أي ملف لغة، فلا تقرأ شيئاً
            if not tess_ensure_lang("eng", log):
                raise RuntimeError("نُزّل ملف القراءة لكن Tesseract لم يتعرّف عليه")
            b = have
        else:
            b = tesseract_install(log=log)
        st["ok"] = True
        return b
    except Exception as e:  # noqa
        st["fails"] += 1
        st["error"] = str(e)[:300]
        log("تثبيت قراءة الشاشة تلقائياً: %s" % e)
        return None
    finally:
        try:
            with open(mark, "w", encoding="utf-8") as f:
                json.dump(st, f)
        except OSError:
            pass


def tesseract_install(progress=None, log=print):
    """ستيم دك (النظام للقراءة فقط) ولينكس بلا Tesseract: نسخة AppImage مستقلة داخل مجلد البرنامج."""
    with _TESS_LOCK:  # التثبيت التلقائي والزر في الوقت نفسه: تنزيل واحد
        if tesseract_binary():
            return tesseract_binary()
        return _tesseract_install(progress, log)


def _tesseract_install(progress=None, log=print):
    if not sys.platform.startswith("linux"):
        raise RuntimeError("على هذا النظام ثبّت Tesseract من موقعه (github.com/UB-Mannheim/tesseract/wiki لـ Windows)")
    rel = _http("https://api.github.com/repos/AlexanderP/tesseract-appimage/releases/latest", timeout=30)
    assets = [a for a in rel.get("assets", []) if re.search(r"x86_64\.AppImage$", a.get("name", ""))]
    if not assets:
        raise RuntimeError("لم أجد نسخة Tesseract المناسبة لجهازك")
    assets.sort(key=lambda a: (0 if "lept6" in a["name"] else 1, a["name"]))
    dest = os.path.join(_tess_dir(), "tesseract.AppImage")
    log("⏳ تنزيل %s..." % assets[0]["name"])
    download(assets[0]["browser_download_url"], dest, progress, timeout=60)
    os.chmod(dest, 0o755)
    try:  # نفكّها مرة واحدة: كل قراءة بعدها تعمل مباشرة (لا FUSE ولا فكّ مع كل لقطة)
        import subprocess
        import shutil
        shutil.rmtree(os.path.join(_tess_dir(), "squashfs-root"), ignore_errors=True)
        subprocess.run([dest, "--appimage-extract"], cwd=_tess_dir(), capture_output=True, timeout=300)
    except Exception as e:  # noqa
        log("تنبيه: %s" % e)
    try:
        tess_ensure_lang("eng", log)
    except Exception as e:  # noqa — الإنجليزية غالباً مرفقة داخل AppImage
        log("تنبيه: %s" % e)
    b = tesseract_binary()
    if not b or not tesseract_langs(b):
        raise RuntimeError("نُزّل Tesseract لكنه لم يعمل على هذا الجهاز")
    return b


_TESS_NO_DATA = re.compile(r"Error opening data file|Failed loading language|couldn't load any languages", re.I)


def ocr_tesseract(png, lang="eng"):
    try:
        return _ocr_tesseract(png, lang)
    except RuntimeError as e:
        if not _TESS_NO_DATA.search(str(e)):
            raise
    # الأداة موجودة وملف اللغة ناقص (ستيم دك): ننزّله ونعيد القراءة، وإلا فالإنجليزية إن وُجدت
    try:
        ok = tess_ensure_lang(lang, screen_log)
    except Exception as e:  # noqa
        screen_log("ملف قراءة اللغة %s: %s" % (lang, e))
        ok = False
    if not ok and (lang == "eng" or "eng" not in tesseract_langs()):
        raise RuntimeError("ملف قراءة النصوص غير موجود ولم أستطع تنزيله. تأكد من الإنترنت ثم ابدأ ترجمة الشاشة من جديد.")
    return _ocr_tesseract(png, lang if ok else "eng")


def _ocr_tesseract(png, lang="eng"):
    import subprocess
    b = tesseract_binary()
    if not b:
        raise RuntimeError("NEED_TESSERACT")
    r = subprocess.run([b, png, "stdout"] + _tess_data_args() + ["-l", lang, "--psm", "11", "--oem", "1",
                                                         "-c", "tessedit_create_tsv=1"],
                       capture_output=True,
                       timeout=60, env=_tess_env(b), creationflags=_NOWIN)
    out = r.stdout.decode("utf-8", "replace")
    if r.returncode != 0 and not out.strip():
        err = [x for x in r.stderr.decode("utf-8", "replace").splitlines() if x.strip() and "ld.so" not in x]
        raise RuntimeError("Tesseract: " + "\n".join(err)[:300])
    return parse_tesseract_tsv(out)


# ---------------- Vision (المدمج في الماك 10.15+) عبر JavaScript for Automation — بلا مكتبات ----------------
_JXA_ESC = r"""
function esc(s) { return s.replace(/[\u007f-\uffff]/g, function (c) {
    return "\\u" + ("0000" + c.charCodeAt(0).toString(16)).slice(-4); }); }
"""
VISION_JS = _JXA_ESC + r"""
ObjC.import('Foundation');
ObjC.import('Vision');
function run(argv) {
    var url = $.NSURL.fileURLWithPath(argv[0]);
    var req = $.VNRecognizeTextRequest.alloc.init;
    req.recognitionLevel = (argv[2] === 'fast') ? 1 : 0;
    req.usesLanguageCorrection = true;
    try { req.recognitionLanguages = $(argv[1].split(',')); } catch (e) {}
    var h = $.VNImageRequestHandler.alloc.initWithURLOptions(url, $({}));
    var err = $();
    if (!h.performRequestsError($([req]), err)) { return esc(JSON.stringify({error: 'vision failed'})); }
    var res = req.results, out = [];
    for (var i = 0; i < res.count; i++) {
        var o = res.objectAtIndex(i);
        var c = o.topCandidates(1);
        if (!c.count) continue;
        var cand = c.objectAtIndex(0), b = o.boundingBox;
        out.push({t: cand.string.js, c: cand.confidence, x: b.origin.x, y: b.origin.y,
                  w: b.size.width, h: b.size.height});
    }
    return esc(JSON.stringify({lines: out}));
}
"""


def _jxa(name, code, args, timeout=30):
    import subprocess
    os.makedirs(SCREEN_DIR, exist_ok=True)
    fp = os.path.join(SCREEN_DIR, name)
    try:
        with open(fp, encoding="utf-8") as f:
            if f.read() != code:
                raise IOError
    except Exception:  # noqa
        with open(fp, "w", encoding="utf-8") as f:
            f.write(code)
    r = subprocess.run(["osascript", "-l", "JavaScript", fp] + [str(a) for a in args], capture_output=True,
                       timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace").strip()[-300:] or "osascript failed")
    return json.loads(r.stdout.decode("utf-8", "replace").strip() or "null")


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("ليست صورة PNG")
    import struct
    return struct.unpack(">II", head[16:24])


def ocr_vision(png, src_lang="auto", fast=False):
    W, H = png_size(png)
    langs = ",".join(vision_langs(src_lang))
    level = "fast" if fast else "accurate"
    try:
        # 12 ثانية لا 25: القراءة عادة 0.1–0.5ث، وتعلّق الأداة كان يوقف الترجمة 25–50ث (سجل الماك)؛ عند المهلة
        # تُعاد الأداة من جديد وتُكمل الطريقة البديلة
        r = _MacHelper.call({"cmd": "ocr", "path": png, "langs": langs, "level": level,
                             "detect": src_lang == "detect"}, timeout=12)
    except Exception:  # noqa — احتياط: الطريقة القديمة
        r = _jxa("vision_ocr.js", VISION_JS, [png, langs, level])
    if not isinstance(r, dict) or r.get("error"):
        raise RuntimeError("Vision: %s" % ((r or {}).get("error") if isinstance(r, dict) else r))
    out = []
    for o in r.get("lines") or []:
        if (o.get("c") or 0) < 0.3:
            continue
        x, w, h = o["x"] * W, o["w"] * W, o["h"] * H
        y = (1.0 - o["y"] - o["h"]) * H  # Vision: الأصل أسفل اليسار
        out.append({"text": o.get("t") or "", "x": int(x), "y": int(y), "w": int(w), "h": int(h), "conf": o.get("c")})
    return out


# ---------------- Windows OCR (المدمج في ويندوز 10 و11) عبر PowerShell دائمة — بلا تنزيل ----------------
WIN_OCR_PS = r"""
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = [Text.Encoding]::UTF8
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, [Type]$t) {
    $task = $asTask.MakeGenericMethod($t).Invoke($null, @($op))
    $null = $task.Wait(-1)
    $task.Result
}
$avail = @([Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages | ForEach-Object { $_.LanguageTag })
$engines = @{}
function Get-Engine([string]$lang) {
    if ($engines.ContainsKey($lang)) { return $engines[$lang] }
    $e = $null
    $base = ($lang -split '-')[0]
    foreach ($tag in @($lang) + @($avail | Where-Object { $_ -like "$base*" })) {
        if (-not $tag) { continue }
        $l = New-Object Windows.Globalization.Language $tag
        if ([Windows.Media.Ocr.OcrEngine]::IsLanguageSupported($l)) {
            $e = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($l)
            if ($e) { break }
        }
    }
    $engines[$lang] = $e
    return $e
}
[Console]::Out.WriteLine((ConvertTo-Json -Compress @{ready = $true; langs = $avail}))
[Console]::Out.Flush()
while ($true) {
    $line = [Console]::In.ReadLine()
    if ($null -eq $line) { break }
    if (-not $line) { continue }
    try {
        $q = $line | ConvertFrom-Json
        $eng = Get-Engine $q.lang
        if (-not $eng) {
            $json = ConvertTo-Json -Compress @{error = 'NO_LANG'; have = $avail}
        } else {
            $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($q.path)) ([Windows.Storage.StorageFile])
            $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
            $dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
            $bmp = Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
            $res = Await ($eng.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
            $out = New-Object System.Collections.ArrayList
            foreach ($ln in $res.Lines) {
                $x1 = 1e9; $y1 = 1e9; $x2 = 0; $y2 = 0
                foreach ($w in $ln.Words) {
                    $r = $w.BoundingRect
                    if ($r.X -lt $x1) { $x1 = $r.X }
                    if ($r.Y -lt $y1) { $y1 = $r.Y }
                    if ($r.X + $r.Width -gt $x2) { $x2 = $r.X + $r.Width }
                    if ($r.Y + $r.Height -gt $y2) { $y2 = $r.Y + $r.Height }
                }
                $null = $out.Add(@{t = $ln.Text; x = [int]$x1; y = [int]$y1; w = [int]($x2 - $x1); h = [int]($y2 - $y1)})
            }
            $bmp.Dispose(); $stream.Dispose()
            $json = ConvertTo-Json -Compress -Depth 4 @{lines = @($out.ToArray()); lang = $eng.RecognizerLanguage.LanguageTag}
        }
    } catch {
        $json = ConvertTo-Json -Compress @{error = $_.Exception.Message}
    }
    [Console]::Out.WriteLine($json)
    [Console]::Out.Flush()
}
"""

_WIN_LANG = {"auto": "en-US", "en": "en-US", "ja": "ja", "zh": "zh-Hans", "zh-CN": "zh-Hans", "zh-TW": "zh-Hant",
             "ko": "ko", "ru": "ru", "fr": "fr", "de": "de", "es": "es", "it": "it", "pt": "pt", "pl": "pl",
             "tr": "tr", "nl": "nl"}


class _LineTool(object):
    """أداة قراءة تبقى تعمل في عملية وحدها: طلب JSON في سطر، ورده في سطر. النموذج يُحمَّل مرة لا مع كل لقطة،
    وتعليقها أو انهيارها لا يمس البرنامج. الوارث يعطي الاسم وأمر التشغيل (_open)."""
    NAME = ""
    RENEW = None  # عدد الطلبات التي تُستبدل العملية بعدها
    _inst = None
    _lock = threading.Lock()

    @classmethod
    def call(cls, req, timeout=30):
        with cls._lock:
            if cls._inst is None or cls._inst.p.poll() is not None or (cls.RENEW and cls._inst.n >= cls.RENEW):
                if cls._inst is not None:
                    cls._inst.close()
                cls._inst = None
                cls._inst = cls()
            h = cls._inst
            try:
                return h._call(req, timeout)
            except Exception:
                h.close()
                cls._inst = None
                raise

    @classmethod
    def shut(cls):
        """يوقف الأداة ويعيد ذاكرتها للجهاز؛ أول طلب بعده يشغّلها من جديد."""
        with cls._lock:
            if cls._inst is not None:
                cls._inst.close()
                cls._inst = None

    def _open(self):
        """(الأمر، ملف الأخطاء، إعدادات Popen)"""
        raise NotImplementedError

    def __init__(self):
        import subprocess
        import queue
        cmd, self.errf, kw = self._open()
        with open(self.errf, "wb") as ef:
            self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=ef, **kw)
        self.q = queue.Queue()
        self.n = 0
        threading.Thread(target=self._read, daemon=True).start()
        try:
            first = self.q.get(timeout=40)
        except queue.Empty:
            first = None
        if not first or not first.get("ready"):
            self.close()
            raise RuntimeError("%s لم يبدأ: %s" % (self.NAME, self._err()))
        self.langs = first.get("langs") or []

    def _err(self):
        try:
            with open(self.errf, encoding="utf-8", errors="replace") as f:
                return f.read().strip()[-300:]
        except OSError:
            return ""

    def _read(self):
        with self.p.stdout as f:
            for ln in iter(f.readline, b""):
                try:
                    self.q.put(json.loads(ln.decode("utf-8-sig", "replace")))
                except ValueError:
                    pass
        self.q.put(None)

    def _call(self, req, timeout):
        import queue
        self.n += 1
        self.p.stdin.write((json.dumps(req) + "\n").encode("utf-8"))
        self.p.stdin.flush()
        try:
            r = self.q.get(timeout=timeout)
        except queue.Empty:
            raise RuntimeError("%s لم يستجب" % self.NAME)
        if r is None:
            err = self._err()
            screen_log("%s توقف: %s" % (self.NAME, err))
            raise RuntimeError("%s توقف: %s" % (self.NAME, err))
        return r

    def close(self):
        try:
            self.p.kill()
            self.p.wait(5)
            self.p.stdin.close()
        except Exception:  # noqa
            pass


class _WinOcr(_LineTool):
    """Windows OCR المدمج عبر PowerShell."""
    NAME = "قارئ النصوص المدمج في Windows"
    RENEW = 500
    _lock = threading.Lock()

    def _open(self):
        os.makedirs(SCREEN_DIR, exist_ok=True)
        fp = os.path.join(SCREEN_DIR, "win_ocr.ps1")
        with open(fp, "w", encoding="utf-8-sig") as f:
            f.write(WIN_OCR_PS)
        return (["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", fp],
                os.path.join(SCREEN_DIR, "win_ocr.err"), {"creationflags": _NOWIN})


def ocr_windows(png, src_lang="auto"):
    src = (src_lang or "auto").strip()
    lang = _WIN_LANG.get(src) or _WIN_LANG.get(src.split("-")[0]) or src
    r = _WinOcr.call({"cmd": "ocr", "path": os.path.abspath(png), "lang": lang})
    if r.get("error") == "NO_LANG":
        raise RuntimeError("NO_WIN_LANG:%s:%s" % (lang, ",".join(r.get("have") or [])))
    if r.get("error"):
        raise RuntimeError("Windows OCR: %s" % r["error"])
    out = []
    cjk = lang.split("-")[0] in ("ja", "zh", "ko")
    for o in r.get("lines") or []:
        t = o.get("t") or ""
        if cjk:  # ويندوز يضع مسافة بين كل حرفين في الصينية واليابانية
            t = re.sub(r"(?<=[　-鿿가-힯＀-￯]) (?=[　-鿿가-힯＀-￯])",
                       "", t)
        out.append({"text": t, "x": int(o["x"]), "y": int(o["y"]), "w": int(o["w"]), "h": int(o["h"])})
    return out


# ---------------- RapidOCR (لينكس / ستيم دك، واحتياط ويندوز): نماذج PaddleOCR بـ onnxruntime على المعالج ----------------
# أدق من Tesseract على نصوص الألعاب ولا «يرى» كلاماً في الخلفيات (تقارير ستيم دك: «Sol le»، «GAIDE HIKE»).
# قارئان جنباً إلى جنب: "v6" (PP-OCRv6 small، يقرأ اليابانية أيضاً) و"v3" السابق. يُثبَّتان في الخلفية، ثم يقيسهما الجهاز
# نفسه (rapid_probe): الجديد لا يُستخدم حتى يقرأ صورة الفحص هنا وبسرعة مقبولة، وإلا بقي السابق. وTesseract بعدهما.
RAPID_PKGS = {"v6": "rapidocr==3.10.1", "v3": "rapidocr_onnxruntime==1.2.3"}
RAPID_DEPS = ("onnxruntime", "opencv-python-headless", "pyclipper", "shapely", "six", "pyyaml", "Pillow", "numpy",
              "omegaconf", "colorlog", "tqdm", "requests")
RAPID_MIN_SCORE = 0.6
# الكورية وحدها ليست في PP-OCRv6: نموذج قراءتها (PP-OCRv5، رخصة Apache-2.0) يُنزَّل حين تظهر لعبة كورية فقط
RAPID_KO_URL = ("https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.10.0/onnx/PP-OCRv5/rec/"
                "korean_PP-OCRv5_rec_mobile.onnx")
RAPID_KO_SHA = "cd6e2ea50f6943ca7271eb8c56a877a5a90720b7047fe9c41a2e541a25773c9b"
RAPID_KO_RETRY = 600
RAPID_SLOWER = 1.5  # الجديد أبطأ من السابق على هذا الجهاز بأكثر من هذا ← يبقى السابق
_RAPID = {"fails": 0}
_RAPID_LOCK = threading.Lock()

# عملية القارئ. أولويتها منخفضة فاللعبة قبلها، ولا تعمل إلا والترجمة تعمل (نحو 330 ميغابايت تعود للجهاز بعدها).
RAPID_PY = r'''
import json, os, sys, time
kind, threads = sys.argv[1], int(sys.argv[2])
out = os.fdopen(os.dup(1), "w", encoding="utf-8", newline="\n")
os.dup2(2, 1)  # ما تطبعه المكتبات لا يختلط بالردود
try:
    os.nice(10)
    with open("/proc/self/autogroup", "w") as f:  # لينكس يوزّع المعالج على المجموعات أولاً، فأولوية العملية وحدها لا تكفي
        f.write("10")
except Exception:
    pass


def send(o):
    out.write(json.dumps(o) + "\n")
    out.flush()


if kind in ("v6", "ko"):
    import logging
    logging.disable(logging.CRITICAL)
    from rapidocr import RapidOCR
    cfg = {"Global.use_cls": False, "Det.limit_type": "max", "Det.limit_side_len": 960,
           "Global.text_score": 0.0,  # الضعيف يصل أيضاً: صندوق نص بلا حروف يعني لغة لا يعرفها (rapid_unread)
           "EngineConfig.onnxruntime.intra_op_num_threads": threads}
    if kind == "ko":
        from rapidocr import LangRec, ModelType, OCRVersion
        cfg.update({"Rec.lang_type": LangRec.KOREAN, "Rec.ocr_version": OCRVersion.PPOCRV5,
                    "Rec.model_type": ModelType.MOBILE, "Rec.model_path": sys.argv[3]})
    eng = RapidOCR(params=cfg)

    def read(img):
        r = eng(img)
        return [] if r.boxes is None else [[b.tolist(), t, float(s)] for b, t, s in zip(r.boxes, r.txts, r.scores)]
else:
    from rapidocr_onnxruntime import RapidOCR
    eng = RapidOCR()

    def read(img):
        return [[[[float(x), float(y)] for x, y in b], t, float(s)] for b, t, s in (eng(img)[0] or [])]


def probe():
    import cv2
    import numpy as np
    img = np.full((800, 1280, 3), (52, 38, 30), np.uint8)
    rows = ["New Game", "Load Game", "Options", "Quit"]
    for i, t in enumerate(rows):
        cv2.putText(img, t, (980, 90 + 60 * i), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (240, 240, 240), 2, cv2.LINE_AA)
    for i, t in enumerate(["Welcome to the village, traveler.", "The elder has been waiting for you."]):
        cv2.putText(img, t, (90, 640 + 50 * i), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (240, 240, 240), 2, cv2.LINE_AA)
    secs = []
    for _ in range(4):
        t0 = time.time()
        got = read(img)
        secs.append(time.time() - t0)
    return {"text": " ".join(x[1] for x in got), "sec": sorted(secs[1:])[1]}


send({"ready": True})
for ln in sys.stdin:
    try:
        q = json.loads(ln)
        send(probe() if q["cmd"] == "probe" else {"lines": read(q["path"])})
    except Exception as e:
        send({"error": "%s: %s" % (type(e).__name__, str(e)[-300:])})
'''


def _rapid_dir():
    return os.path.join(CACHE_DIR, "rapidocr")


def rapid_installed(kind):
    """هل القارئ مثبّت بمكتباته؟ (لا يعني أنه يعمل: rapid_probe)"""
    import importlib.util
    try:
        return all(importlib.util.find_spec(m) is not None
                   for m in (RAPID_PKGS[kind].split("==")[0], "onnxruntime", "cv2"))
    except (ImportError, ValueError):
        return False


def _rapid_state():
    """نتيجة القياس على هذا الجهاز {"pkg","cpu","ver","use","v6","v3"}، أو {} إن لم يُقس أو تغيّر القارئ أو المعالج."""
    try:
        with open(os.path.join(_rapid_dir(), "reader.json"), encoding="utf-8") as f:
            st = json.load(f)
    except (OSError, ValueError):
        return {}
    ok = isinstance(st, dict) and st.get("pkg") == RAPID_PKGS["v6"] and st.get("cpu") == os.cpu_count()
    return st if ok else {}


def _rapid_save(st):
    os.makedirs(_rapid_dir(), exist_ok=True)
    fp = os.path.join(_rapid_dir(), "reader.json")
    with open(fp + ".tmp", "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False)
    os.replace(fp + ".tmp", fp)


def rapid_kind():
    """القارئ المستخدم: "v6" بعد أن يثبت على هذا الجهاز، وإلا "v3" السابق إن كان مثبّتاً، وإلا None."""
    if _rapid_state().get("use") == "v6" and rapid_installed("v6"):
        return "v6"
    return "v3" if rapid_installed("v3") else None


def rapidocr_available():
    return rapid_kind() is not None


def rapidocr_install(log=print):
    """يثبّت القارئين (بلا opencv الكاملة: نسخة headless تكفي وأصغر). يرفع خطأ إن فشل، ولا يمس ما كان مثبّتاً."""
    import importlib
    import subprocess
    with _RAPID_LOCK:
        need = [k for k in ("v6", "v3") if not rapid_installed(k)]
        if not need:
            return True
        for pk in [list(RAPID_DEPS)] + [[RAPID_PKGS[k], "--no-deps"] for k in need]:
            log("تجهيز قارئ الشاشة: %s" % " ".join(p for p in pk if not p.startswith("-")))
            r = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check"] + pk,
                               capture_output=True, text=True, creationflags=_NOWIN)
            if r.returncode != 0:
                raise RuntimeError("تعذر تثبيت قارئ الشاشة: %s" % (r.stderr or r.stdout)[-300:])
        importlib.invalidate_caches()
        if not all(rapid_installed(k) for k in need):
            raise RuntimeError("ثُبّت قارئ الشاشة لكنه لم يعمل")
        return True


def rapid_pick(v6, v3):
    """أي القارئين يُستخدم؟ v6/v3: رد الفحص {"text","sec"} أو {"error"}. الجديد يلزمه أن يقرأ صورة الفحص كلها."""
    def good(r):
        t = re.sub(r"\W+", "", (r or {}).get("text") or "").lower()
        return all(w in t for w in ("loadgame", "options", "village", "waitingforyou"))
    if not good(v6):
        return "v3"
    return "v3" if good(v3) and v6["sec"] > RAPID_SLOWER * v3["sec"] else "v6"


def rapid_probe():
    """يقيس القارئين على هذا الجهاز مرة واحدة ويحفظ أيهما يُستخدم. قياس رفض الجديد يُعاد مع إصدار جديد من البرنامج.
    True إن صار الجديد هو المستخدم الآن."""
    st = _rapid_state()
    if not rapid_installed("v6") or st.get("use") == "v6" or st.get("ver") == VERSION:
        return False
    st = {"pkg": RAPID_PKGS["v6"], "cpu": os.cpu_count(), "ver": VERSION}
    for k in ("v6", "v3"):
        tool = None
        try:
            if not rapid_installed(k):
                raise RuntimeError("غير مثبّت")
            tool = _RapidReader(k)  # عملية للقياس وحده: لا تمس جلسة ترجمة تعمل
            st[k] = tool._call({"cmd": "probe"}, 90)
        except Exception as e:  # noqa — قارئ لا يعمل هنا: الآخر
            st[k] = {"error": str(e)[-300:]}
        finally:
            if tool is not None:
                tool.close()
    st["use"] = rapid_pick(st["v6"], st["v3"])
    _rapid_save(st)
    screen_log("قياس القارئ على هذا الجهاز (%s نواة): %s ← %s" % (st["cpu"], "، ".join(
        "%s %s" % (k, "%.2fث" % st[k]["sec"] if "sec" in st[k] else st[k].get("error")) for k in ("v6", "v3")), st["use"]))
    return st["use"] == "v6"


def rapidocr_auto_install(log=print):
    """لينكس / ستيم دك وويندوز: يثبّت القارئ في الخلفية ويقيسه (إعادة المحاولة بعد 6 ساعات). True إن صار قارئ أدق جاهزاً الآن."""
    if not (sys.platform.startswith("linux") or os.name == "nt"):
        return False
    had = rapidocr_available()
    if not (rapid_installed("v6") and rapid_installed("v3")):
        mark = os.path.join(_rapid_dir(), "auto_install.json")
        try:
            with open(mark, encoding="utf-8") as f:
                st = json.load(f)
        except (OSError, ValueError):
            st = {}
        if time.time() - float(st.get("last") or 0) < TESS_AUTO_RETRY and st.get("pkg") == RAPID_PKGS["v6"]:
            return False
        os.makedirs(_rapid_dir(), exist_ok=True)
        st = {"last": time.time(), "fails": int(st.get("fails") or 0), "pkg": RAPID_PKGS["v6"]}
        try:
            rapidocr_install(log=log)
            st["ok"] = True
        except Exception as e:  # noqa
            st["fails"] += 1
            st["error"] = str(e)[:300]
            log("تثبيت RapidOCR تلقائياً: %s" % e)
        try:
            with open(mark, "w", encoding="utf-8") as f:
                json.dump(st, f)
        except OSError:
            pass
    try:
        return rapid_probe() or (not had and rapidocr_available())
    except OSError as e:
        log("قياس قارئ الشاشة: %s" % e)
        return False


class _RapidReader(_LineTool):
    """قارئ RapidOCR في عملية وحده."""
    NAME = "قارئ الشاشة RapidOCR"
    _lock = threading.Lock()
    more = []

    def __init__(self, kind=None):
        self.kind = kind or rapid_kind() or "v3"
        super().__init__()

    def _open(self):
        os.makedirs(_rapid_dir(), exist_ok=True)
        fp = os.path.join(_rapid_dir(), "reader.py")
        with open(fp + ".tmp%d" % threading.get_ident(), "w", encoding="utf-8") as f:
            f.write(RAPID_PY)
        os.replace(f.name, fp)
        # 4 خيوط على الأكثر (نصف معالج ستيم دك)، وتقديم اللعبة على القارئ بالأولوية لا بتقليلها أكثر
        cmd = [sys.executable, fp, self.kind, str(min(4, os.cpu_count() or 4))] + self.more
        # ويندوز: 0x4000 أولوية أقل من العادية
        kw = {"creationflags": _NOWIN | 0x4000} if os.name == "nt" else {"start_new_session": True}
        return cmd, os.path.join(_rapid_dir(), "reader-%s.err" % self.kind), kw


class _KoReader(_RapidReader):
    """القارئ نفسه بنموذج الكورية (يقرأ معها اللاتينية)، في عملية وحده."""
    NAME = "قارئ الكورية"
    _inst = None
    _lock = threading.Lock()

    def __init__(self):
        self.more = [rapid_ko_model(fetch=False) or ""]
        super().__init__("ko")


def readers_shut():
    """توقف القارئات التي في عمليات وحدها، وتعود ذاكرتها للجهاز."""
    _MacHelper.shut()
    _WinOcr.shut()
    _RapidReader.shut()
    _KoReader.shut()


def rapid_ko_model(fetch=True):
    """مسار نموذج الكورية إن كان جاهزاً، وإلا None. fetch: يُنزَّل في الخلفية فلا تنتظره القراءة."""
    fp = os.path.join(_rapid_dir(), "korean_PP-OCRv5_rec_mobile.onnx")
    if os.path.isfile(fp):
        return fp
    with _RAPID_LOCK:
        if not fetch or not rapid_installed("v6") or time.time() < _RAPID.get("ko_next", 0):
            return None
        _RAPID["ko_next"] = time.time() + RAPID_KO_RETRY

    def job():
        import hashlib
        try:
            screen_log("تنزيل نموذج قراءة الكورية (مرة واحدة)")
            download(RAPID_KO_URL, fp + ".new", timeout=60)
            with open(fp + ".new", "rb") as f:
                ok = hashlib.sha256(f.read()).hexdigest() == RAPID_KO_SHA
            if not ok:
                os.remove(fp + ".new")
                raise RuntimeError("الملف الذي وصل ليس هو")
            os.replace(fp + ".new", fp)
            screen_log("نموذج الكورية جاهز")
        except Exception as e:  # noqa — بلا إنترنت: يُعاد بعد مهلة، وTesseract يقرأ حتى ذلك
            screen_log("نموذج الكورية لم يُنزَّل: %s" % e)
    threading.Thread(target=job, daemon=True).start()
    return None


def ocr_korean(png, fetch=True):
    """يقرأ الكورية بنموذجها، وإلا Tesseract إن وُجد، وإلا None."""
    if rapid_ko_model(fetch):
        try:
            r = _KoReader.call({"cmd": "ocr", "path": os.path.abspath(png)})
            if not r.get("error"):
                return parse_rapidocr(r.get("lines"))
            screen_log("قارئ الكورية: %s" % r["error"])
        except Exception as e:  # noqa
            screen_log("قارئ الكورية: %s" % e)
    if fetch and tesseract_binary():
        try:
            return ocr_tesseract(png, "kor")
        except Exception as e:  # noqa
            screen_log("Tesseract والكورية: %s" % e)
    return None


def rapid_unread(raw):
    """كم صندوق نص وجده القارئ ولم يقرأ فيه حروفاً تكفي عرضه؟ نص كوري عرضه 14 ضعف ارتفاعه يعود نقطة."""
    n = 0
    for box, text, score in raw or []:
        w, h = box[1][0] - box[0][0], max(1.0, box[3][1] - box[0][1])
        if w >= 2.5 * h and sum(1 for c in text or "" if c.isalnum()) < 0.35 * w / h:
            n += 1
    return n


def parse_rapidocr(res, min_score=RAPID_MIN_SCORE):
    """نتيجة RapidOCR [(أربع نقاط، نص، ثقة)] ← أسطر {"text","x","y","w","h","conf"}."""
    out = []
    for box, text, score in res or []:
        try:
            score = float(score)
        except (TypeError, ValueError):
            continue
        text = (text or "").strip()
        if not text or score < min_score:
            continue
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        x1, y1 = int(min(xs)), int(min(ys))
        out.append({"text": text, "x": x1, "y": y1, "w": int(max(xs)) - x1, "h": int(max(ys)) - y1,
                    "conf": score * 100})
    out.sort(key=lambda l: (l["y"], l["x"]))
    return out


def ocr_rapid(png, src_lang="auto"):
    """يقرأ بـ RapidOCR: الكورية بنموذجها، وكل ما سواها بالقارئ المستخدم."""
    lines = ocr_korean(png) if (src_lang or "").split("-")[0] == "ko" else None
    return parse_rapidocr(rapid_raw(png)) if lines is None else lines


def rapid_raw(png):
    """ما يعطيه القارئ المستخدم كما هو. فشل الجديد (تعليق أو انهيار) ← هذه اللقطة بالسابق، وفشلان متتاليان ← السابق من الآن."""
    kind = rapid_kind()
    try:
        r = _RapidReader.call({"cmd": "ocr", "path": os.path.abspath(png)})
        if r.get("error"):
            raise RuntimeError("RapidOCR: %s" % r["error"])
        _RAPID["fails"] = 0
    except Exception as e:  # noqa
        if kind != "v6" or not rapid_installed("v3"):
            raise
        _RAPID["fails"] += 1
        screen_log("القارئ الجديد ← السابق: %s" % e)
        if _RAPID["fails"] >= 2:
            _rapid_save(dict(_rapid_state(), use="v3", ver=VERSION, v6={"error": str(e)[-300:]}))
            _RapidReader.shut()
            return rapid_raw(png)
        tool = _RapidReader("v3")
        try:
            r = tool._call({"cmd": "ocr", "path": os.path.abspath(png)}, 30)
        finally:
            tool.close()
        if r.get("error"):
            raise RuntimeError("RapidOCR: %s" % r["error"])
    _RAPID["blank"] = rapid_unread(r.get("lines"))
    return r.get("lines") or []


def changed_zone(old, new, w, h, paras):
    """الجزء الذي تغيّر من الشاشة (x، y، عرض، ارتفاع) ليُقرأ وحده، أو None إن لزمت قراءة الشاشة كلها.
    old/new المصغّرتان (screen_changed) عند آخر قراءة والآن، وparas ما قُرئ حينها. كل فقرة إما داخله كاملة أو خارجه كاملة."""
    sw, sh = SCREEN_SIG_SIZE
    if not old or len(old) != sw * sh or len(new) != len(old):
        return None
    hit = [i for i in range(len(new)) if abs(old[i] - new[i]) > 2]
    if not hit:
        return None
    lhs = sorted(_line_of(p) for p in paras)
    pad = max(16.0, 0.02 * h, lhs[len(lhs) // 2] if lhs else 0)
    xs, ys = [i % sw for i in hit], [i // sw for i in hit]
    a, b = min(xs) * w / float(sw) - pad, min(ys) * h / float(sh) - pad
    c, d = (max(xs) + 1) * w / float(sw) + pad, (max(ys) + 1) * h / float(sh) + pad
    left = list(paras)
    grown = True
    while grown:
        grown = False
        for p in list(left):
            m = max(pad, _line_of(p))
            if p["x"] - m < c and p["x"] + p["w"] + m > a and p["y"] - m < d and p["y"] + p["h"] + m > b:
                a, b = min(a, p["x"] - m), min(b, p["y"] - m)
                c, d = max(c, p["x"] + p["w"] + m), max(d, p["y"] + p["h"] + m)
                left.remove(p)
                grown = True
    a, b, c, d = int(max(0, a)), int(max(0, b)), int(min(w, c)), int(min(h, d))
    return (a, b, c - a, d - b) if (c - a) * (d - b) <= 0.5 * w * h else None


def zone_merge(paras, zone, fresh):
    """ما قُرئ سابقاً خارج الجزء، مع ما قُرئ الآن داخله (بإحداثيات الجزء)."""
    x, y, w, h = zone
    keep = [p for p in paras if p["x"] + p["w"] <= x or p["x"] >= x + w or p["y"] + p["h"] <= y or p["y"] >= y + h]
    return sorted(keep + [dict(p, x=p["x"] + x, y=p["y"] + y) for p in fresh], key=lambda p: (p["y"], p["x"]))


def screen_backend():
    """(محرك القراءة، سبب عدم التوفر). vision على الماك، tesseract على لينكس/ستيم دك (وويندوز إن ثُبّت)."""
    if sys.platform == "darwin":
        try:
            ver = tuple(int(x) for x in (platform_mac_ver().split(".") + ["0"])[:2])
        except ValueError:
            ver = (99, 0)
        if ver >= (10, 15):
            return "vision", ""
        return None, "قراءة الشاشة تحتاج macOS 10.15 أو أحدث"
    if os.name == "nt" and not cfg_get_safe("screen_tesseract"):
        # ويندوز: القارئ المدمج أسرع بكثير (0.03ث مقابل 1.5ث لـ RapidOCR في فحص ويندوز) ودقته على نصوص الألعاب
        # مثله؛ RapidOCR احتياطه حين لا يعرف لغة اللعبة (حزمة اللغة غير مثبتة) أو يفشل
        return "winocr", ""
    if sys.platform.startswith("linux") and rapidocr_available():
        return "rapidocr", ""
    if tesseract_binary():
        return "tesseract", ""
    if sys.platform.startswith("linux"):
        return None, "NEED_TESSERACT"
    return None, "ثبّت Tesseract لـ Windows (github.com/UB-Mannheim/tesseract/wiki) ثم أعد المحاولة"


def platform_mac_ver():
    import platform
    return platform.mac_ver()[0] or "0"


def ocr_lines(png, backend, src_lang="auto"):
    """يقرأ صورة ويعيد أسطرها كما هي [{"text","x","y","w","h","conf"}]."""
    if backend == "vision":
        lines = ocr_vision(png, src_lang)
    elif backend == "winocr":
        try:
            lines = ocr_windows(png, src_lang)
        except RuntimeError as e:  # لغة اللعبة غير مثبتة في ويندوز، أو القارئ لم يعمل: RapidOCR ثم Tesseract
            if rapidocr_available():
                screen_log("Windows OCR ← RapidOCR: %s" % e)
                lines = ocr_rapid(png, src_lang)
            elif tesseract_binary():
                screen_log("Windows OCR ← Tesseract: %s" % e)
                lines = ocr_tesseract(png, tess_lang(src_lang))
            else:
                raise
    elif backend == "rapidocr":
        try:
            lines = ocr_rapid(png, src_lang)
        except Exception as e:  # noqa — نموذج تالف أو مكتبة ناقصة: قارئ ويندوز المدمج أو Tesseract إن وُجد
            if os.name == "nt":
                screen_log("RapidOCR ← Windows OCR: %s" % e)
                lines = ocr_windows(png, src_lang)
            elif tesseract_binary():
                screen_log("RapidOCR ← Tesseract: %s" % e)
                lines = ocr_tesseract(png, tess_lang(src_lang))
            else:
                raise
    elif backend == "tesseract":
        lines = ocr_tesseract(png, tess_lang(src_lang))
    else:
        raise RuntimeError("لا يوجد محرك قراءة للشاشة")
    return lines


def ocr_image(png, backend, src_lang="auto", cut=None):
    """يقرأ صورة ويعيد الفقرات [{"text","x","y","w","h","lh","n"}] بإحداثيات الصورة."""
    lines = ocr_lines(png, backend, src_lang)
    return [p for p in merge_lines(lines, cut) if ocr_worth(p["text"])]


# ---------------- نوافذ النظام: قائمتها ومكانها ----------------
MAC_WINDOWS_JS = _JXA_ESC + r"""
ObjC.import('CoreGraphics');
function run(argv) {
    var arr = ObjC.deepUnwrap(ObjC.castRefToObject($.CGWindowListCopyWindowInfo(17, 0))) || [];
    var out = [];
    for (var i = 0; i < arr.length; i++) {
        var w = arr[i], b = w.kCGWindowBounds || {};
        out.push({id: w.kCGWindowNumber, pid: w.kCGWindowOwnerPID, owner: w.kCGWindowOwnerName || '',
                  title: w.kCGWindowName || '', layer: w.kCGWindowLayer || 0, alpha: w.kCGWindowAlpha,
                  x: b.X || 0, y: b.Y || 0, w: b.Width || 0, h: b.Height || 0});
    }
    return esc(JSON.stringify(out));
}
"""


# أداة JavaScript دائمة على الماك: تبقى تعمل طوال الجلسة بدل تشغيل osascript وتحميل Vision مع كل لقطة
MAC_HELPER_JS = _JXA_ESC + r"""
ObjC.import('Foundation');
ObjC.import('Vision');
ObjC.import('CoreGraphics');
var OUT = $.NSFileHandle.fileHandleWithStandardOutput;
function emit(o) { OUT.writeData($(esc(JSON.stringify(o)) + "\n").dataUsingEncoding($.NSUTF8StringEncoding)); }
function windows() {
    var arr = ObjC.deepUnwrap(ObjC.castRefToObject($.CGWindowListCopyWindowInfo(17, 0))) || [];
    var out = [];
    for (var i = 0; i < arr.length; i++) {
        var w = arr[i], b = w.kCGWindowBounds || {};
        out.push({id: w.kCGWindowNumber, pid: w.kCGWindowOwnerPID, owner: w.kCGWindowOwnerName || '',
                  title: w.kCGWindowName || '', layer: w.kCGWindowLayer || 0, alpha: w.kCGWindowAlpha,
                  x: b.X || 0, y: b.Y || 0, w: b.Width || 0, h: b.Height || 0});
    }
    return out;
}
function exists(id) {  // 0 = كل النوافذ، حتى المخفية والمصغّرة والتي في مساحة أخرى
    var arr = ObjC.deepUnwrap(ObjC.castRefToObject($.CGWindowListCopyWindowInfo(0, 0))) || [];
    return arr.some(function (w) { return w.kCGWindowNumber === id; });
}
function ocr(q) {
    var req = $.VNRecognizeTextRequest.alloc.init;
    req.recognitionLevel = (q.level === 'fast') ? 1 : 0;
    req.usesLanguageCorrection = true;
    try { req.recognitionLanguages = $(q.langs.split(',')); } catch (e) {}
    if (q.detect) { try { req.automaticallyDetectsLanguage = true; } catch (e) {} }
    var h = $.VNImageRequestHandler.alloc.initWithURLOptions($.NSURL.fileURLWithPath(q.path), $({}));
    if (!h.performRequestsError($([req]), $())) { return {error: 'vision failed'}; }
    var res = req.results, out = [];
    for (var i = 0; i < res.count; i++) {
        var o = res.objectAtIndex(i), c = o.topCandidates(1);
        if (!c.count) continue;
        var cand = c.objectAtIndex(0), b = o.boundingBox;
        out.push({t: cand.string.js, c: cand.confidence, x: b.origin.x, y: b.origin.y,
                  w: b.size.width, h: b.size.height});
    }
    return {lines: out};
}
function run(argv) {
    var IN = $.NSFileHandle.fileHandleWithStandardInput, buf = '';
    emit({ready: true});
    while (true) {
        var d = IN.availableData;
        if (!d || d.length == 0) return '';
        buf += $.NSString.alloc.initWithDataEncoding(d, $.NSUTF8StringEncoding).js;
        var k;
        while ((k = buf.indexOf("\n")) >= 0) {
            var line = buf.slice(0, k);
            buf = buf.slice(k + 1);
            if (!line) continue;
            try {
                var q = JSON.parse(line);
                emit(q.cmd === 'windows' ? {windows: windows()} :
                     q.cmd === 'exists' ? {exists: exists(q.id)} : ocr(q));
            } catch (e) { emit({error: String(e)}); }
        }
    }
}
"""


class _MacHelper(_LineTool):
    """عملية osascript واحدة تبقى تعمل: قائمة النوافذ والقراءة بلا تكلفة تشغيل أداة جديدة في كل لقطة."""
    NAME = "أداة القراءة على Mac"
    RENEW = 400  # احتياطاً من تراكم الذاكرة فيها
    _lock = threading.Lock()

    def _open(self):
        os.makedirs(SCREEN_DIR, exist_ok=True)
        fp = os.path.join(SCREEN_DIR, "mac_helper.js")
        with open(fp, "w", encoding="utf-8") as f:
            f.write(MAC_HELPER_JS)
        return ["osascript", "-l", "JavaScript", fp], os.path.join(SCREEN_DIR, "mac_helper.err"), {}

    def _call(self, req, timeout):
        r = _LineTool._call(self, req, timeout)
        if r.get("error") and "windows" not in r and "lines" not in r:
            screen_log("أداة macOS: " + str(r["error"])[:300])
        return r


def _mac_raw_windows():
    try:
        raw = _MacHelper.call({"cmd": "windows"}, timeout=15).get("windows")
        if raw is None:
            raise RuntimeError
    except Exception:  # noqa — احتياط: الطريقة القديمة (تشغيل لكل طلب)
        raw = _jxa("windows.js", MAC_WINDOWS_JS, [], timeout=15)
    return raw or []


class _MacWindows:
    """قائمة النوافذ من CoreGraphics مباشرة (جزء من الألف من الثانية)، بلا انتظار الأداة وهي تقرأ لقطة:
    يُعرف بها فوراً أن اللاعب انتقل إلى برنامج آخر. بلا أسماء ولا عناوين."""
    _inst = None

    def __init__(self):
        import ctypes as C
        lib = "/System/Library/Frameworks/%s.framework/%s"

        class Rect(C.Structure):
            _fields_ = [("x", C.c_double), ("y", C.c_double), ("w", C.c_double), ("h", C.c_double)]
        self.C, self.Rect = C, Rect
        self.cg = C.cdll.LoadLibrary(lib % ("CoreGraphics", "CoreGraphics"))
        self.cf = C.cdll.LoadLibrary(lib % ("CoreFoundation", "CoreFoundation"))
        for f, res, args in ((self.cg.CGWindowListCopyWindowInfo, C.c_void_p, [C.c_uint32, C.c_uint32]),
                             (self.cg.CGRectMakeWithDictionaryRepresentation, C.c_bool, [C.c_void_p, C.c_void_p]),
                             (self.cf.CFArrayGetCount, C.c_long, [C.c_void_p]),
                             (self.cf.CFArrayGetValueAtIndex, C.c_void_p, [C.c_void_p, C.c_long]),
                             (self.cf.CFDictionaryGetValue, C.c_void_p, [C.c_void_p, C.c_void_p]),
                             (self.cf.CFNumberGetValue, C.c_bool, [C.c_void_p, C.c_long, C.c_void_p]),
                             (self.cf.CFRelease, None, [C.c_void_p])):
            f.restype, f.argtypes = res, args
        self.keys = {k: C.c_void_p.in_dll(self.cg, "kCGWindow" + n) for k, n in (
            ("id", "Number"), ("pid", "OwnerPID"), ("layer", "Layer"), ("alpha", "Alpha"), ("b", "Bounds"))}

    def _num(self, d, k):
        v, x = self.cf.CFDictionaryGetValue(d, self.keys[k]), self.C.c_double()
        return x.value if v and self.cf.CFNumberGetValue(v, 13, self.C.byref(x)) else 0.0  # kCFNumberDoubleType

    def read(self):
        arr = self.cg.CGWindowListCopyWindowInfo(17, 0)  # الظاهرة على الشاشة، بلا عناصر سطح المكتب
        if not arr:
            return []
        out = []
        try:
            for i in range(self.cf.CFArrayGetCount(arr)):
                d, r = self.cf.CFArrayGetValueAtIndex(arr, i), self.Rect()
                b = self.cf.CFDictionaryGetValue(d, self.keys["b"])
                if not b or not self.cg.CGRectMakeWithDictionaryRepresentation(b, self.C.byref(r)):
                    continue
                w = {k: int(self._num(d, k)) for k in ("id", "pid", "layer")}
                out.append(dict(w, alpha=self._num(d, "alpha"), x=int(r.x), y=int(r.y), w=int(r.w), h=int(r.h)))
        finally:
            self.cf.CFRelease(arr)
        return out

    @classmethod
    def list(cls):
        if cls._inst is None:
            cls._inst = cls()
        return cls._inst.read()


def mac_displays():
    """مقاسات الشاشات المتصلة بالنقاط: [(عرض، ارتفاع)]."""
    import ctypes as C

    class Rect(C.Structure):
        _fields_ = [("x", C.c_double), ("y", C.c_double), ("w", C.c_double), ("h", C.c_double)]
    try:
        cg = C.cdll.LoadLibrary("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        ids, n = (C.c_uint32 * 16)(), C.c_uint32()
        cg.CGGetActiveDisplayList(16, ids, C.byref(n))
        cg.CGDisplayBounds.restype = Rect
        cg.CGDisplayBounds.argtypes = [C.c_uint32]
        rects = [cg.CGDisplayBounds(ids[i]) for i in range(n.value)]
        return [(r.w, r.h) for r in rects]
    except Exception:  # noqa
        return []


_MAC_REGULAR = set()


def mac_regular_app(pid):
    """تطبيق عادي له أيقونة في الـ Dock (لعبة)، لا نافذة نظام (الـ Dock، مركز الإشعارات...)."""
    if pid in _MAC_REGULAR:
        return True
    try:
        o = _ObjC.get()
        a = o.send(o.cls("NSRunningApplication"), "runningApplicationWithProcessIdentifier:", o.C.c_void_p,
                   (o.C.c_int,), int(pid))
        ok = bool(a) and o.send(o.C.c_void_p(a), "activationPolicy", o.C.c_long) == 0
    except Exception:  # noqa
        ok = False
    if ok:
        _MAC_REGULAR.add(pid)
    return ok


def _covers_display(w, displays):
    # الشاشة ذات النتوء: ملء الشاشة قد يبدأ تحته
    return any(w["w"] >= dw * 0.98 and w["h"] >= dh * 0.92 for dw, dh in displays)


def mac_filter_windows(raw, displays, is_app, keep=None):
    """نوافذ التطبيقات من قائمة النظام. الأصل المستوى 0، لكن اللعبة بملء الشاشة ترفع نافذتها ما دامت نشطة
    (Wine: ‏26، أو فوق CGShieldingWindowLevel إن غيّرت الدقة؛ وSDL مثلها)، فكانت تختفي من القائمة لحظة العودة
    للعبة: تتوقف الترجمة بعد أول جملة، ويختار الاختصار النافذة التي خلفها.
    keep: رقم النافذة التي نتابعها، تُقبل مهما كان مستواها."""
    out = []
    for w in raw:
        if w.get("alpha") is not None and w["alpha"] < 0.05:
            continue
        lay = int(w.get("layer") or 0)
        if lay and int(w["id"]) != keep and not (
                lay > 0 and _covers_display(w, displays) and is_app(int(w.get("pid") or 0))):
            continue
        out.append({"id": int(w["id"]), "pid": int(w.get("pid") or 0), "owner": w.get("owner") or "",
                    "title": w.get("title") or "", "x": int(w["x"]), "y": int(w["y"]), "w": int(w["w"]),
                    "h": int(w["h"]), "scale": 1.0, "layer": lay})
    return out  # من الأمام للخلف: أول نافذة هي النشطة


def _mac_windows(keep=None):
    return mac_filter_windows(_mac_raw_windows(), mac_displays(), mac_regular_app, keep)


def mac_track(win, wins=None, exists=None, displays=None):
    """متابعة نافذة اللعبة: (النافذة، "ok") أو (None, "hidden") إن غابت مؤقتاً (مساحة أخرى، مصغّرة)
    أو (None, "gone") إن أُغلقت. لعبة فتحت نافذة جديدة لملء الشاشة: ننتقل إليها."""
    wins = _mac_windows(keep=win["id"]) if wins is None else wins
    for w in wins:
        if w["id"] == win["id"]:
            return w, "ok"
    if exists is None:
        exists = bool(_MacHelper.call({"cmd": "exists", "id": int(win["id"])}, timeout=15).get("exists"))
    same = [w for w in wins if w["pid"] == win.get("pid") and w["w"] >= 200 and w["h"] >= 150]
    if exists:
        same = [w for w in same if _covers_display(w, mac_displays() if displays is None else displays)]
    if same:
        return max(same, key=lambda w: w["w"] * w["h"]), "ok"
    return None, "hidden" if exists else "gone"


class _X11:
    """قراءة نوافذ X11 (ستيم دك ولينكس) عبر libX11 مباشرة — بلا xdotool ولا wmctrl."""
    _inst = None
    _err_cb = None

    @classmethod
    def get(cls):
        if cls._inst is None:
            cls._inst = cls()
        return cls._inst

    _by_name = {}

    @classmethod
    def on(cls, display):
        """اتصال بشاشة X محددة (وضع الألعاب في ستيم دك فيه أكثر من شاشة: Steam على الأولى والألعاب على غيرها)."""
        if display not in cls._by_name:
            cls._by_name[display] = cls(display)
        return cls._by_name[display]

    def __init__(self, display=None):
        import ctypes
        import ctypes.util
        C = ctypes
        x = C.cdll.LoadLibrary(C.util.find_library("X11") or "libX11.so.6")
        self.C, self.x = C, x
        x.XOpenDisplay.restype = C.c_void_p
        x.XOpenDisplay.argtypes = [C.c_char_p]
        x.XDefaultRootWindow.restype = C.c_ulong
        x.XDefaultRootWindow.argtypes = [C.c_void_p]
        x.XInternAtom.restype = C.c_ulong
        x.XInternAtom.argtypes = [C.c_void_p, C.c_char_p, C.c_int]
        x.XGetWindowProperty.argtypes = [C.c_void_p, C.c_ulong, C.c_ulong, C.c_long, C.c_long, C.c_int, C.c_ulong,
                                         C.POINTER(C.c_ulong), C.POINTER(C.c_int), C.POINTER(C.c_ulong),
                                         C.POINTER(C.c_ulong), C.POINTER(C.c_void_p)]
        x.XFree.argtypes = [C.c_void_p]
        x.XGetGeometry.argtypes = [C.c_void_p, C.c_ulong, C.POINTER(C.c_ulong), C.POINTER(C.c_int),
                                   C.POINTER(C.c_int), C.POINTER(C.c_uint), C.POINTER(C.c_uint),
                                   C.POINTER(C.c_uint), C.POINTER(C.c_uint)]
        x.XTranslateCoordinates.argtypes = [C.c_void_p, C.c_ulong, C.c_ulong, C.c_int, C.c_int, C.POINTER(C.c_int),
                                            C.POINTER(C.c_int), C.POINTER(C.c_ulong)]
        x.XChangeProperty.argtypes = [C.c_void_p, C.c_ulong, C.c_ulong, C.c_ulong, C.c_int, C.c_int, C.c_void_p,
                                      C.c_int]
        x.XFlush.argtypes = [C.c_void_p]
        _X11.ignore_errors(x)
        self.d = x.XOpenDisplay(display.encode() if display else None)
        if not self.d:
            raise RuntimeError("لا يوجد عرض X11 (جلسة Wayland؟)")
        self.root = x.XDefaultRootWindow(self.d)
        self._atoms = {}
        self.lock = threading.RLock()  # اتصال واحد يُستخدم من الواجهة ومن خيوط الخلفية

    @classmethod
    def ignore_errors(cls, x):
        """أخطاء X (نافذة أُغلقت لحظة القراءة) تُنهي البرنامج كله افتراضياً: نتجاهلها."""
        import ctypes
        if cls._err_cb is None:
            cls._err_cb = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)(lambda d, e: 0)
            x.XSetErrorHandler.argtypes = [ctypes.c_void_p]
            x.XSetErrorHandler(ctypes.cast(cls._err_cb, ctypes.c_void_p))

    def atom(self, name):
        a = self._atoms.get(name)
        if a is None:
            a = self._atoms[name] = self.x.XInternAtom(self.d, name.encode(), 0)
        return a

    def prop(self, win, name, kind="long"):
        C = self.C
        at, af, n, after, data = C.c_ulong(), C.c_int(), C.c_ulong(), C.c_ulong(), C.c_void_p()
        if self.x.XGetWindowProperty(self.d, win, self.atom(name), 0, 65536, 0, 0, C.byref(at), C.byref(af),
                                     C.byref(n), C.byref(after), C.byref(data)) != 0 or not data.value:
            return None
        try:
            if af.value == 32:
                arr = C.cast(data, C.POINTER(C.c_ulong))
                return [arr[i] for i in range(n.value)]
            raw = C.string_at(data, n.value * (af.value // 8))
            return raw.decode("utf-8", "replace") if kind == "str" else raw
        finally:
            self.x.XFree(data)

    def geometry(self, win):
        with self.lock:
            return self._geometry(win)

    def _geometry(self, win):
        C = self.C
        r, x, y, w, h, b, dp = C.c_ulong(), C.c_int(), C.c_int(), C.c_uint(), C.c_uint(), C.c_uint(), C.c_uint()
        if not self.x.XGetGeometry(self.d, win, C.byref(r), C.byref(x), C.byref(y), C.byref(w), C.byref(h),
                                   C.byref(b), C.byref(dp)):
            return None
        rx, ry, ch = C.c_int(), C.c_int(), C.c_ulong()
        self.x.XTranslateCoordinates(self.d, win, self.root, 0, 0, C.byref(rx), C.byref(ry), C.byref(ch))
        return rx.value, ry.value, w.value, h.value

    def windows(self):
        with self.lock:
            return self._windows()

    def _windows(self):
        ids = self.prop(self.root, "_NET_CLIENT_LIST_STACKING") or self.prop(self.root, "_NET_CLIENT_LIST") or []
        active = (self.prop(self.root, "_NET_ACTIVE_WINDOW") or [0])[0]
        hidden = self.atom("_NET_WM_STATE_HIDDEN")
        out = []
        for wid in reversed(ids):  # من الأمام للخلف
            if hidden in (self.prop(wid, "_NET_WM_STATE") or []):
                continue
            g = self.geometry(wid)
            if not g:
                continue
            title = self.prop(wid, "_NET_WM_NAME", "str") or self.prop(wid, "WM_NAME", "str") or ""
            cls = (self.prop(wid, "WM_CLASS", "str") or "").split("\x00")
            out.append({"id": int(wid), "pid": int((self.prop(wid, "_NET_WM_PID") or [0])[0]),
                        "owner": (cls[1] if len(cls) > 1 and cls[1] else cls[0]) or "", "title": title,
                        "x": g[0], "y": g[1], "w": g[2], "h": g[3], "scale": 1.0})
        out.sort(key=lambda w: 0 if w["id"] == active else 1)
        return out

    def hidden(self, wid):
        """نافذة مصغّرة أو في سطح مكتب آخر؟ مكانها عند X11 يبقى كما كان، فالمكان وحده لا يقول ذلك."""
        with self.lock:
            return (self.prop(wid, "WM_STATE") or [1])[0] == 3 or \
                self.atom("_NET_WM_STATE_HIDDEN") in (self.prop(wid, "_NET_WM_STATE") or [])

    def active(self):
        """النافذة النشطة، أو None (لا مدير نوافذ، أو تطبيق Wayland لا يراه X11)."""
        with self.lock:
            wid = (self.prop(self.root, "_NET_ACTIVE_WINDOW") or [0])[0]
            g = self._geometry(wid) if wid else None
            return {"id": int(wid), "pid": int((self.prop(wid, "_NET_WM_PID") or [0])[0]),
                    "x": g[0], "y": g[1], "w": g[2], "h": g[3]} if g else None

    def set_cardinal(self, win, name, value):
        """خاصية رقمية على نافذتنا (مثل GAMESCOPE_EXTERNAL_OVERLAY كي يعرضها وضع الألعاب في ستيم دك)."""
        C = self.C
        v = (C.c_ulong * 1)(value)
        with self.lock:
            self.x.XChangeProperty(self.d, win, self.atom(name), self.atom("CARDINAL"), 32, 0, C.cast(v, C.c_void_p),
                                   1)
            self.x.XFlush(self.d)


def _win32_active():
    """النافذة النشطة على ويندوز بحدودها كلها، أو None."""
    import ctypes
    from ctypes import wintypes as W
    u = ctypes.windll.user32
    u.GetForegroundWindow.restype = W.HWND
    hwnd, rc, pid = u.GetForegroundWindow(), W.RECT(), W.DWORD()
    if not hwnd or u.IsIconic(W.HWND(hwnd)) or not u.GetWindowRect(W.HWND(hwnd), ctypes.byref(rc)):
        return None
    u.GetWindowThreadProcessId(W.HWND(hwnd), ctypes.byref(pid))
    return {"id": int(hwnd), "pid": int(pid.value), "x": rc.left, "y": rc.top, "w": rc.right - rc.left,
            "h": rc.bottom - rc.top}


def _win32_hidden(wid):
    """نافذة مصغّرة، أو في سطح مكتب افتراضي آخر (cloaked)."""
    import ctypes
    from ctypes import wintypes as W
    if ctypes.windll.user32.IsIconic(W.HWND(wid)):
        return True
    v = W.DWORD()
    try:
        return ctypes.windll.dwmapi.DwmGetWindowAttribute(W.HWND(wid), 14, ctypes.byref(v), 4) == 0 and bool(v.value)
    except OSError:
        return False


def win_exclusive():
    """ويندوز: برنامج يحتكر الشاشة كلها (Direct3D exclusive)؟ لا تظهر فوقه أي طبقة ولا يُصوَّر."""
    try:
        import ctypes
        v = ctypes.c_int()
        return ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(v)) == 0 and v.value == 3
    except Exception:  # noqa
        return False


def window_points(w, screens):
    """نافذة ببكسلات الجهاز (كما يعطيها ويندوز وX11) ← (x، y، عرض، ارتفاع بنقاط Qt، تكبير شاشتها).
    screens: [(x، y، عرض، ارتفاع، تكبير)] بنقاط Qt. أصل كل شاشة عند Qt ببكسلات الجهاز، والتكبير لما داخلها وحده:
    قسمة المكان كله على تكبير الشاشة الأولى كانت تضع الترجمة بعيداً عن اللعبة على الشاشة الثانية."""
    def on(s):
        x, y, sw, sh, d = s
        return max(0, min(w["x"] + w["w"], x + sw * d) - max(w["x"], x)) * max(
            0, min(w["y"] + w["h"], y + sh * d) - max(w["y"], y))
    x, y, _w, _h, d = max(screens, key=on)
    return (int(round(x + (w["x"] - x) / d)), int(round(y + (w["y"] - y) / d)),
            max(1, int(round(w["w"] / d))), max(1, int(round(w["h"] / d))), d)


def window_again(win):
    """نافذة أخرى لعملية اللعبة نفسها (لعبة أعادت إنشاء نافذتها عند ملء الشاشة)، أو None."""
    if not win.get("pid"):
        return None
    same = [w for w in list_windows() if w["pid"] == win["pid"] and w["id"] != win["id"]]
    return max(same, key=lambda w: w["w"] * w["h"]) if same else None


def game_view(win):
    """(حال اللعبة كما في game_in_front، أو "hidden" مصغّرة، نافذتها الآن إن عُرفت). خفيفة: تُستدعى ثلاث مرات في الثانية.
    ويندوز ولينكس: النافذة النشطة وحدها، فوقها طبقات شفافة لبرامج أخرى (NVIDIA وDiscord) لا تحجب شيئاً."""
    if sys.platform == "darwin":
        wins = _MacWindows.list()
        if not wins:
            return "front", None
        return game_in_front(win, wins, os.getpid()), next((w for w in wins if w["id"] == win["id"]), None)
    if win.get("id") and (_win32_hidden(win["id"]) if os.name == "nt" else _X11.get().hidden(win["id"])):
        return "hidden", None
    act = _win32_active() if os.name == "nt" else _X11.get().active()
    return game_in_front(win, [act, dict(win)] if act else [dict(win)]), None


def _win32_windows():
    import ctypes
    from ctypes import wintypes as W
    C_PDWORD = ctypes.POINTER(W.DWORD)
    u = ctypes.windll.user32
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = W.HANDLE
    k.CloseHandle.argtypes = [W.HANDLE]
    k.QueryFullProcessImageNameW.argtypes = [W.HANDLE, W.DWORD, W.LPWSTR, C_PDWORD]
    out = []
    names = {}

    def exe_of(pid):
        if pid in names:
            return names[pid]
        n = ""
        h = k.OpenProcess(0x1000, False, pid)
        if h:
            buf = ctypes.create_unicode_buffer(520)
            size = W.DWORD(520)
            if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                n = os.path.splitext(os.path.basename(buf.value))[0]
            k.CloseHandle(h)
        names[pid] = n
        return n

    def cb(hwnd, _l):
        if not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd):
            return True
        ln = u.GetWindowTextLengthW(hwnd)
        if ln <= 0:
            return True
        buf = ctypes.create_unicode_buffer(ln + 1)
        u.GetWindowTextW(hwnd, buf, ln + 1)
        rc = W.RECT()
        u.GetClientRect(hwnd, ctypes.byref(rc))
        pt = W.POINT(0, 0)
        u.ClientToScreen(hwnd, ctypes.byref(pt))
        pid = W.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        out.append({"id": int(hwnd), "pid": int(pid.value), "owner": exe_of(pid.value), "title": buf.value,
                    "x": pt.x, "y": pt.y, "w": rc.right, "h": rc.bottom, "scale": 1.0})
        return True
    proc = ctypes.WINFUNCTYPE(ctypes.c_bool, W.HWND, W.LPARAM)(cb)
    u.EnumWindows(proc, 0)
    fg = u.GetForegroundWindow()
    out.sort(key=lambda w: 0 if w["id"] == fg else 1)
    return out


def list_windows():
    """نوافذ التطبيقات الظاهرة من الأمام للخلف (أولها النشطة)، بلا نوافذ هذا البرنامج ولا الصغيرة جداً.
    كل نافذة: id pid owner title x y w h (منطقة المحتوى بإحداثيات الشاشة)."""
    if sys.platform == "darwin":
        wins = _mac_windows()
    elif os.name == "nt":
        wins = _win32_windows()
    else:
        wins = _X11.get().windows()
    me = os.getpid()
    return [w for w in wins if w["pid"] != me and w["w"] >= 200 and w["h"] >= 150]


def window_by_id(wid, wins=None):
    if sys.platform.startswith("linux") and wins is None:
        try:
            g = _X11.get().geometry(wid)
            return {"id": wid, "x": g[0], "y": g[1], "w": g[2], "h": g[3]} if g and g[2] > 0 else None
        except Exception:  # noqa
            return None
    if wins is None:
        wins = _mac_windows(keep=wid) if sys.platform == "darwin" else list_windows()
    for w in wins:
        if w["id"] == wid:
            return w
    return None


def _over(a, b):
    """نصيب النافذة b الذي تغطيه a (0..1)."""
    w = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
    h = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
    return max(0, w) * max(0, h) / float(max(1, b["w"] * b["h"]))


def game_in_front(win, wins, me=0):
    """هل اللعبة هي ما يراه اللاعب؟ "front" نعم، "covered" فوقها نافذة برنامج آخر، "absent" ليست على الشاشة.
    wins: من الأمام للخلف. نوافذ النظام الشفافة (الـ Dock، شريط القوائم، طبقتنا) لا تُحسب."""
    covered = False
    for w in wins:
        if w["id"] == win["id"] or (w["pid"] == win.get("pid") and w["w"] >= 200 and w["h"] >= 150):
            return "covered" if covered else "front"
        lay = w.get("layer") or 0
        if w["pid"] == win.get("pid") or not 0 <= lay < 20 or (lay and w["pid"] == me) or w.get("alpha", 1) < 0.05:
            continue
        if _over(w, win) >= (0.5 if lay else 0.05):  # المستويات فوق الصفر: لوحات صغيرة عائمة (فيديو مصغّر، إشعار)
            covered = True
    return "absent"


def shot_extra_top(iw, ih, w, h):
    """صفوف زائدة أعلى لقطة النافذة. الماك بملء الشاشة يصوّر معها شريط العنوان المخفي فوقها (نافذة ملحقة)،
    فتصير اللقطة أطول من النافذة، ويقع كل نص تحت مكانه."""
    extra = ih - int(round(h * iw / float(max(1, w))))
    return extra if 2 <= extra <= ih * 0.2 else 0


def in_title_bar(p, w, h, displays):
    """نص شريط عنوان النافذة على الماك (اللقطة تشمله) وليس من اللعبة. p والمقاسات بالنقاط."""
    return p["n"] == 1 and p["y"] + p["h"] <= 32 and abs(p["x"] + p["w"] / 2.0 - w / 2.0) <= w * 0.1 \
        and not _covers_display({"w": w, "h": h}, displays)


def screen_gap(interval, cost, still):
    """المهلة قبل اللقطة التالية (جزء من الألف من الثانية)، أو None (المؤقت وحده). cost: ثواني آخر لقطة وقراءتها،
    فالجهاز المثقل يُصوَّر أقل. still: لقطات متتالية لم يتغير فيها شيء."""
    base = {700: 60, 1200: 250}.get(interval)
    if base is None:
        return None
    fast = base < 100
    calm = 0 if still < 3 else (200 if fast else 600) if still < 20 else (400 if fast else 1000)
    return int(min(3000, max(base, calm, cost * (500 if fast else 1000))))


def descendant_pids(pid):
    """العمليات المتفرعة من عملية التشغيل (Wine / Steam / سكربت التشغيل يفتح اللعبة كعملية ابنة)."""
    import subprocess
    kids = {}
    try:
        if sys.platform.startswith("linux"):
            for d in os.listdir("/proc"):
                if d.isdigit():
                    try:
                        st = open("/proc/%s/stat" % d).read()
                        ppid = int(st[st.rfind(")") + 2:].split()[1])
                        kids.setdefault(ppid, []).append(int(d))
                    except Exception:  # noqa
                        pass
        elif os.name != "nt":
            r = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, timeout=10)
            for ln in r.stdout.decode().splitlines():
                a = ln.split()
                if len(a) == 2:
                    kids.setdefault(int(a[1]), []).append(int(a[0]))
    except Exception:  # noqa
        pass
    out, todo = {pid}, [pid]
    while todo:
        for c in kids.get(todo.pop(), []):
            if c not in out:
                out.add(c)
                todo.append(c)
    return out


_WIN_SKIP = re.compile(r"(?i)^(steam|steamwebhelper|finder|dock|plasmashell|krunner|kwin|gnome-shell|explorer|"
                       r"game arabizer|python\d?(\.\d+)?|terminal|iterm2|konsole|discord|firefox|chrome|safari|"
                       r"systemsettings|code|gamehub|crossover|whisky)$")


def guess_game_window(wins, hints=(), pids=()):
    """أنسب نافذة للعبة: من عملية التشغيل نفسها، أو اسمها يشبه اسم اللعبة/ملفها، والأكبر والأمامية أولاً."""
    def words(s):
        return set(w for w in re.findall(r"[a-z0-9]{3,}", (s or "").lower()))
    hw = set()
    for h in hints:
        hw |= words(h)
    best, score_best = None, 0
    for i, w in enumerate(wins):
        s = 0
        if pids and w.get("pid") in pids:
            s += 100
        ww = words(w.get("title")) | words(w.get("owner"))
        s += 25 * len(hw & ww)
        if _WIN_SKIP.match((w.get("owner") or "").strip()):
            s -= 60
        s += min(w["w"] * w["h"], 4000000) / 400000.0  # الأكبر أرجح
        s += max(0, 6 - i)  # الأمامية أرجح
        if s > score_best:
            best, score_best = w, s
    return best if score_best >= 20 else None


def window_label(w):
    t = (w.get("title") or "").strip()
    o = (w.get("owner") or "").strip()
    name = "%s — %s" % (o, t) if o and t and o.lower() not in t.lower() else (t or o or "نافذة %s" % w.get("id"))
    return "%s  (%d×%d)" % (name, w.get("w", 0), w.get("h", 0))


def mac_shot_tmp(tag="shot"):
    """ملف مؤقت لصورة نافذة. الاسم ظاهر (لا يبدأ بنقطة): screencapture رفض ‎.tmp.png‎ على ماك 27
    («cannot write file to intended destination»)، ويكتب shot_<pid>.png في ترجمة الشاشة بلا مشكلة."""
    os.makedirs(SCREEN_DIR, exist_ok=True)
    return os.path.join(SCREEN_DIR, "%s_%d.png" % (tag, os.getpid()))


def mac_capture(wid, dest):
    """صورة نافذة واحدة فقط على الماك (لا تظهر فيها طبقتنا فوقها)."""
    import subprocess
    try:
        os.remove(dest)
    except OSError:
        pass
    r = subprocess.run(["screencapture", "-x", "-o", "-t", "png", "-l%d" % int(wid), dest], capture_output=True,
                       timeout=20)
    if r.returncode != 0 or not os.path.isfile(dest):
        raise RuntimeError("تعذر تصوير النافذة: " + r.stderr.decode("utf-8", "replace").strip()[-200:])
    return dest


def mac_screen_access(request=False):
    """إذن «تسجيل الشاشة» على الماك (10.15+). None = لم نستطع المعرفة."""
    try:
        import ctypes
        cg = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        f = cg.CGRequestScreenCaptureAccess if request else cg.CGPreflightScreenCaptureAccess
        f.restype = ctypes.c_bool
        return bool(f())
    except Exception:  # noqa
        return None


# ---------------- ذاكرة ترجمات الشاشة (لكل لعبة) ----------------
def screen_mem_key(root=None, win=None):
    if root:
        e = lib_get(root) or {}
        base = e.get("name") or game_name(root)
    else:
        base = (win or {}).get("owner") or (win or {}).get("title") or "screen"
    k = re.sub(r"[^\w\-]+", "_", base.lower(), flags=re.UNICODE).strip("_")[:60] or "screen"
    return k


def _regions_path():
    return os.path.join(SCREEN_DIR, "regions.json")


def screen_regions_get(key):
    """مناطق الترجمة المحفوظة لهذه اللعبة: [[x, y, w, h], ...] نسباً من نافذتها (0..1)، أو [] = النافذة كاملة."""
    try:
        with open(_regions_path(), encoding="utf-8") as f:
            r = json.load(f).get(key) or []
        return [[float(v) for v in x][:4] for x in r if len(x) >= 4][:SCREEN_REGIONS_MAX]
    except (OSError, ValueError, TypeError):
        return []


def screen_regions_set(key, regions):
    try:
        with open(_regions_path(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    clean = []
    for x, y, w, h in (regions or [])[:SCREEN_REGIONS_MAX]:
        x, y = max(0.0, min(1.0, x)), max(0.0, min(1.0, y))
        w, h = max(0.0, min(1.0 - x, w)), max(0.0, min(1.0 - y, h))
        if w > 0.01 and h > 0.01:
            clean.append([round(x, 4), round(y, 4), round(w, 4), round(h, 4)])
    if clean:
        d[key] = clean
    else:
        d.pop(key, None)
    os.makedirs(SCREEN_DIR, exist_ok=True)
    with open(_regions_path(), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    return clean


def region_rects(regions, w, h):
    """المناطق بالبكسل داخل صورة بحجم w×h: [(x, y, w, h)]. بلا مناطق: الصورة كلها."""
    out = []
    for rx, ry, rw, rh in regions or []:
        x, y = int(rx * w), int(ry * h)
        ww, hh = max(1, min(w - x, int(round(rw * w)))), max(1, min(h - y, int(round(rh * h))))
        if ww > 4 and hh > 4:
            out.append((x, y, ww, hh))
    return out or [(0, 0, w, h)]


def screen_fold(k):
    """المفتاح بلا ما يخلط القارئ بينه من حروف (I وl و1، وO و0، وq وg، وrn وm) وبلا مسافات. نصان بالمفتاح نفسه هما
    الجملة نفسها. كل فرق آخر (رقم، كلمة، نفي، جملة ناقصة) جملة أخرى لها ترجمتها."""
    out = []
    for w in k.split():
        if w.isdigit() and len(w) > 1:
            out.append("#%s#" % w)  # الأعداد لا تُقرَّب: 10 ليست 16
            continue
        w = w.replace("ail", "a!l")  # fail وfall كلمتان، لا خطأ قراءة
        out.append(w.translate(_OCR_ALIKE).replace("rn", "m"))
    return "".join(out)


_OCR_ALIKE = str.maketrans("i1|0q5", "lllogs")


_STYLE_TAGS = re.compile(r"\{/?(?:i|b|u|s|w|p|nw|fast|cps|color|size|font|alpha|outlinecolor|k|vspace|space)(?:=[^{}]*)?\}"
                         r"|</?(?:i|b|u|s|color|size|font|nobr|br)(?:[ =][^<>]*)?/?>", re.I)


def game_translations(root):
    """{مفتاح النص: {النص: ترجمته}} مما عُرّبت به اللعبة: ترجمة الشاشة تعرضه بصياغته بلا طلب جديد. وسوم التنسيق تُحذف،
    وما فيه متغيرات لا يُقرأ من الشاشة كما كُتب، فيُترك."""
    out = {}

    def add(k, v):
        if not isinstance(v, str) or not has_arabic(v):
            return
        k, v = (" ".join(_STYLE_TAGS.sub("", x).split()) for x in (clean_ocr(k), saved_fix(k, v)))
        n = screen_norm(k)
        if n and n not in _WORD_NAMES and not re.search(r"[\[\]{}\\<>%\uFB50-\uFDFF\uFE70-\uFEFC]", k + v):
            out.setdefault(n, {})[k] = v
    for fp in reversed(_memory_files(root)):  # ذاكرة اللعبة نفسها آخراً: هي الأحدث
        if os.path.abspath(fp) == os.path.abspath(_draft_path(root)):
            continue
        try:
            with open(fp, encoding="utf-8") as f:
                d = json.load(f)
            d = d.get("memory", d)
        except Exception:  # noqa
            continue
        for k, v in d.items() if isinstance(d, dict) else ():
            add(k, v)
    for k, v in manual_load(root).items():  # ما كتبه اللاعب بيده أولاً
        add(k, v)
    return out


class ScreenMemory:
    """النص المقروء ← ترجمته، محفوظ على الجهاز. القراءة التي أخطأت في حرف متشابه تأخذ ترجمة الجملة نفسها."""
    REV = "\x00rev"  # في الملف: روجع ما حفظته المطابقة القديمة، ومعه ما ينتظر ترجمة جديدة

    def __init__(self, key, path=None):
        self.path = path or os.path.join(SCREEN_DIR, "memory", key + ".json")
        self.mem = {}
        self.game, self.game_folds = {}, {}  # ترجمات تعريب اللعبة (use_game): لا تُنسخ في ملف الشاشة
        self.lock = threading.Lock()
        self.dirty = 0
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                self.mem = {k: v for k, v in d.items() if isinstance(v, str) and v}
        except Exception:  # noqa
            pass
        rev = self.mem.pop(self.REV, None)
        # ترجمات أُعطيت لجملة أخرى: تُطلب من جديد، وتبقى في الملف حتى تصل ترجمتها
        self.redo = (set(rev.split("\n")[1:]) & set(self.mem) if rev else self._borrowed()) | {
            k for k, v in self.mem.items() if sound_misread(k, v)}
        self.folds = {}
        for k in self.mem:
            if len(k) >= 12 and k not in self.redo:
                self.folds.setdefault(screen_fold(k), k)

    def _borrowed(self):
        """حتى 5.174.0 كانت الجملة تأخذ ترجمة محفوظة تشبهها بنسبة 90% وتُحفظ لها: ترجمة واحدة لجملتين متشابهتين، الثانية
        في الترتيب هي التي أخذتها."""
        import difflib
        same, out = {}, set()
        for k, v in self.mem.items():
            if len(k) >= 12:
                same.setdefault(v, []).append(k)
        for ks in same.values():
            for n, k in enumerate(ks[1:], 1):
                if any(screen_fold(k) != screen_fold(o) and difflib.SequenceMatcher(None, k, o).ratio() >= 0.9
                       for o in ks[:n]):
                    out.add(k)
        return out

    def __len__(self):
        return len(self.mem)

    def use_game(self, tr):
        """tr من game_translations."""
        folds = {}
        for k in tr:
            if len(k) >= 12:
                folds.setdefault(screen_fold(k), k)
        self.game, self.game_folds = tr, folds

    def from_game(self, text):
        """ترجمة النص من تعريب اللعبة، أو None. النص نفسه بترقيمه أولاً («Stop» غير «Stop!!»)، ثم أقلها ترقيماً."""
        k = screen_norm(text)
        same = self.game.get(k) or (self.game.get(self.game_folds.get(screen_fold(k))) if len(k) >= 12 else None)
        if not same:
            return None
        t = " ".join(text.split())
        return same.get(t) or same[min(same, key=lambda s: (len(re.findall(r"[^\w\s]", s)), s.isupper() != t.isupper()))]

    def get(self, text):
        k = screen_norm(text)
        if not k:
            return None
        v = self.game and self.from_game(text)
        if v:
            return v
        with self.lock:
            v = self.mem.get(k) if k not in self.redo else None
            if v or len(k) < 12:
                return v
            o = self.folds.get(screen_fold(k))
            if o:
                v = self.mem[o]
                self._put(k, v)  # المرة القادمة مطابقة مباشرة
                return v
        return None

    def _put(self, k, v):
        self.redo.discard(k)
        if len(k) >= 12:
            self.folds.setdefault(screen_fold(k), k)
        self.mem[k] = v
        self.dirty += 1

    def put(self, text, tr):
        k = screen_norm(text)
        if k and tr:
            with self.lock:
                self._put(k, tr)
            if self.dirty >= 10:
                self.save()

    def save(self):
        with self.lock:
            if not self.dirty:
                return
            data = json.dumps(dict(self.mem, **{self.REV: "\n".join(["1"] + sorted(self.redo))}), ensure_ascii=False)
            self.dirty = 0
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(data)
            os.replace(tmp, self.path)
        except Exception:  # noqa
            pass


def screen_memory_stats():
    d = os.path.join(SCREEN_DIR, "memory")
    n = files = 0
    try:
        for f in os.listdir(d):
            if f.endswith(".json"):
                files += 1
                try:
                    with open(os.path.join(d, f), encoding="utf-8") as fh:
                        n += sum(1 for x in json.load(fh) if x != ScreenMemory.REV)
                except Exception:  # noqa
                    pass
    except OSError:
        pass
    return files, n


# ---------------- الحوار الذي يُكتب حرفاً حرفاً، والنص الثابت فوق مشهد يتحرك ----------------
def text_grew(a, b):
    """b هو a وقد زادت حروفه (مفتاحا screen_norm). آخر حرفين قد يُقرآن خطأ وهما يُكتبان، إلا في نص قصير."""
    a, b = screen_fold(a), screen_fold(b)
    return 2 <= len(a) < len(b) and b.startswith(a if len(a) < 5 else a[:-2])


def _same_spot(a, b):
    """نصان في مكان واحد: السطر الأول نفسه، ومن الحافة نفسها أو حول المحور نفسه."""
    lh = max(a["lh"], b["lh"])
    return abs(a["y"] - b["y"]) < 0.7 * lh and (
        abs(a["x"] - b["x"]) < 1.5 * lh or abs(a["x"] + a["w"] / 2.0 - b["x"] - b["w"] / 2.0) < 1.5 * lh)


def spot_changed(old, new, rects, cell=8):
    """هل تغيّر شيء في هذه الأماكن بين مصغّرتين؟ rects نسب من الشاشة (x0، y0، x1، y1)."""
    sw, sh = SCREEN_SIG_SIZE
    if not old or len(old) != sw * sh or len(new) != len(old):
        return True
    for x0, y0, x1, y1 in rects:
        for y in range(max(0, int(y0 * sh)), min(sh, int(y1 * sh) + 1)):
            for i in range(y * sw + max(0, int(x0 * sw)), y * sw + min(sw, int(x1 * sw) + 1)):
                if abs(old[i] - new[i]) > cell:
                    return True
    return False


class ScreenTyping:
    """يتابع كل نص في مكانه بين القراءات، فتُترجم الجملة حين تكتمل لا مع كل حرف، ولا تختفي ترجمتها بلا سبب:
    - نص يطول في مكانه: لعبة تكتب حوارها حرفاً حرفاً. يُنتظر حتى يثبت، والمكان يُحفظ فتُنتظر جمله التالية من أول حرف.
      نص في مكان لم يُكتب فيه هكذا يُطلب فوراً، وتُعرض ترجمته إن بقي كما هو في اللقطة التالية: لا تتأخر القوائم.
    - جملة تامة كانت معروضة تبقى حتى تصل ترجمة النص الأطول.
    - قراءة واحدة مختلفة قليلاً، أو ناقصة فوق خلفية تتحرك: خطأ قراءة حتى تتكرر."""
    END, MID = 0.35, 0.8  # ثوانٍ يثبت فيها النص قبل ترجمته: منتهٍ بعلامة، أو غير منتهٍ (وقفة الكاتب عند الفاصلة)
    MAX = 8.0  # نص لا يتوقف عن الزيادة يُترجم ما وصل منه

    def __init__(self):
        self.rows = []
        self.slow = []  # أماكن الكتابة: [نص للمكان، رصيد]؛ مكان صارت جمله تظهر كاملة يُنسى

    def _slow(self, p):
        return next((s for s in self.slow if _same_spot(s[0], p)), None)

    def _learn(self, p):
        s = self._slow(p)
        if s:
            s[1] = 4
        else:
            self.slow = self.slow[-7:] + [[p, 4]]

    def _fresh(self, p, now, say=None, held=False):
        return {"p": p, "t": now, "t0": now, "held": held, "say": say, "odd": None, "n": 0, "miss": 0, "new": False}

    def _new(self, p, now, ready):
        s = self._slow(p)
        if s:
            s[1] -= 1
            if s[1] <= 0:
                self.slow.remove(s)
        r = self._fresh(p, now, held=bool(s))
        r["new"] = not s and not self._ended(r) and not ready(p["src"])
        return r

    def feed(self, paras, now, ready):
        """قراءة جديدة. ready(نص): هل ترجمته عندنا؟ يعيد ما يُعرض (view)."""
        import difflib
        left, rows = list(self.rows), []
        for p in paras:
            o = next((r for r in left if _same_spot(r["p"], p)), None)
            if o is None:
                rows.append(self._new(p, now, ready))
                continue
            left.remove(o)
            a, b = screen_norm(o["p"]["src"]), screen_norm(p["src"])
            shown = o["p"]["src"] if not o["held"] and not o["new"] and ready(o["p"]["src"]) else o["say"]
            if a == b:
                rows.append(dict(o, p=p, odd=None, n=0, miss=0, new=False))
            elif text_grew(a, b):
                self._learn(p)
                if shown and not self._ended({"p": {"src": shown}}):
                    shown = None  # نصف جملة: لا تبقى ترجمته
                rows.append(dict(self._fresh(p, now, shown, True), t0=o["t0"] if o["held"] else now))
            elif not o["held"] and len(a) >= 12 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.9:
                if o["n"] >= 2 or (o["odd"] and screen_norm(o["odd"]["src"]) == b):
                    rows.append(self._fresh(p, now, shown))
                else:
                    rows.append(dict(o, odd=p, n=o["n"] + 1, miss=0))
            else:
                rows.append(self._new(p, now, ready))
        for o in left:
            q = o["p"]
            if (q.get("look") or {}).get("moving") and not o["miss"] and not any(
                    q["x"] < p["x"] + p["w"] and p["x"] < q["x"] + q["w"] and q["y"] < p["y"] + p["h"] and p["y"] < q["y"] + q["h"]
                    for p in paras):
                rows.append(dict(o, miss=1))
        self.rows = rows
        self._release(now)
        return self.view()

    def _release(self, now):
        hit = False
        for r in self.rows:
            if r["held"] and (now - r["t"] >= (self.END if self._ended(r) else self.MID) or now - r["t0"] >= self.MAX):
                r["held"] = False
                hit = True
        return hit

    @staticmethod
    def _ended(r):
        return r["p"]["src"].rstrip("\"'»”’」』) ").endswith((".", "!", "?", "…", "。", "！", "？"))

    def touch(self, now):
        """ما زال يُكتب: مكانه يتغير."""
        for r in self.rows:
            if r["held"]:
                r["t"] = now

    def settle(self, now):
        """الشاشة لم تتغير منذ آخر قراءة. True إن تغيّر ما يُعرض."""
        hit = self._release(now)
        for r in self.rows:
            hit = hit or r["new"]
            r["new"] = False
            if r["odd"]:  # القراءة المختلفة هي ما على الشاشة الآن
                shown = r["p"]["src"]
                r.update(self._fresh(r["odd"], now, shown))
                hit = True
        return hit

    def view(self, paras=None):
        """النصوص بترتيبها، وفي كل نص held (يُكتب الآن) وsay (نص تبقى ترجمته معروضة حتى تصل ترجمته). paras: ما عُرض
        آخر مرة، فتبقى ألوانه الأحدث."""
        out = []
        for i, r in enumerate(self.rows):
            p = r["p"]
            if paras and i < len(paras) and paras[i]["src"] == p["src"]:
                p = paras[i]
            out.append(dict(p, held=r["held"] or r["new"], say=r["say"]))
        return out

    def wanted(self):
        """ما يُطلب الآن: كل نص ثابت، وجملة انتهت بعلامة تُطلب مبكراً وتُعرض حين تثبت."""
        return [r["p"]["src"] for r in self.rows if not r["held"] or self._ended(r)]

    def unsure(self):
        """نص ينتظر اللقطة التالية ليُعرض."""
        return any(r["held"] or r["new"] or r["odd"] for r in self.rows)

    def waiting(self):
        """أماكن النصوص التي تُكتب، ومعها ما بعدها حيث تأتي الحروف التالية: (x0، y0، x1، y1)."""
        return [text_spot(r["p"]) for r in self.rows if r["held"]]


def _line_of(p):
    """ارتفاع السطر. لافتة مكتوبة من أعلى إلى أسفل (杂货店): عرض الحرف، لا طول اللافتة كلها."""
    return min(p["lh"], p["w"]) if p.get("n", 1) == 1 and p["h"] > 1.5 * p["w"] else p["lh"]


def text_spot(p):
    lh = _line_of(p)
    return p["x"] - lh, p["y"] - lh, p["x"] + p["w"] + 6 * lh, p["y"] + p["h"] + 2 * lh


# ---------------- الاختصار العام (يعمل واللعبة في المقدمة) ----------------
def parse_hotkey(seq):
    """«Ctrl+Alt+A» ← ({"ctrl","alt"}, "A"). أسماء Qt: Ctrl Alt Shift Meta."""
    parts = [p.strip() for p in re.split(r"\+(?!$)", (seq or "").strip()) if p.strip()]
    if not parts:
        return set(), ""
    mods = set()
    for p in parts[:-1]:
        q = p.lower()
        mods.add({"control": "ctrl", "option": "alt", "cmd": "ctrl", "command": "ctrl", "win": "meta",
                  "super": "meta"}.get(q, q))
    return mods, parts[-1]


_MAC_VK = {"A": 0, "S": 1, "D": 2, "F": 3, "H": 4, "G": 5, "Z": 6, "X": 7, "C": 8, "V": 9, "B": 11, "Q": 12,
           "W": 13, "E": 14, "R": 15, "Y": 16, "T": 17, "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23,
           "9": 25, "7": 26, "8": 28, "0": 29, "O": 31, "U": 32, "I": 34, "P": 35, "L": 37, "J": 38, "K": 40,
           "N": 45, "M": 46, "SPACE": 49, "F1": 122, "F2": 120, "F3": 99, "F4": 118, "F5": 96, "F6": 97, "F7": 98,
           "F8": 100, "F9": 101, "F10": 109, "F11": 103, "F12": 111}


class GlobalHotkey:
    """اختصار على مستوى النظام: Carbon على الماك، XGrabKey على لينكس (X11)، RegisterHotKey على ويندوز.
    callback يُستدعى بلا وسائط (قد يكون من خيط آخر — الواجهة تمرّره لخيطها)."""
    _mac_handler = None
    _mac_cb = [None]
    _mac_cbs = {}   # رقم الاختصار ← الدالة (أكثر من اختصار عام على الماك)
    _mac_next = [0]

    def __init__(self, seq, callback):
        self.seq = seq
        self.cb = callback
        self.ok = False
        self.error = ""
        self._stop = threading.Event()
        self._ref = None
        self._tid = None

    def start(self):
        mods, key = parse_hotkey(self.seq)
        if not key:
            self.error = "لم يُحدَّد اختصار"
            return False
        try:
            if sys.platform == "darwin":
                self._start_mac(mods, key)
            elif os.name == "nt":
                self._start_win(mods, key)
            else:
                self._start_x11(mods, key)
            self.ok = True
        except Exception as e:  # noqa
            self.error = str(e) or e.__class__.__name__
            self.ok = False
        return self.ok

    def stop(self):
        self._stop.set()
        try:
            if sys.platform == "darwin" and self._ref:
                import ctypes
                ctypes.cdll.LoadLibrary("/System/Library/Frameworks/Carbon.framework/Carbon") \
                    .UnregisterEventHotKey(ctypes.c_void_p(self._ref))
                f = GlobalHotkey._mac_cbs.pop(getattr(self, "_hid", None), None)
                if GlobalHotkey._mac_cb[0] is f:
                    GlobalHotkey._mac_cb[0] = next(iter(GlobalHotkey._mac_cbs.values()), None)
            elif os.name == "nt" and self._tid:
                import ctypes
                ctypes.windll.user32.PostThreadMessageW(self._tid, 0x0012, 0, 0)  # WM_QUIT
        except Exception:  # noqa
            pass

    # ---- ماك: Carbon RegisterEventHotKey (لا يحتاج إذن «تسهيلات الاستخدام») ----
    def _start_mac(self, mods, key):
        import ctypes
        C = ctypes
        vk = _MAC_VK.get(key.upper())
        if vk is None:
            raise RuntimeError("المفتاح «%s» غير مدعوم في الاختصار" % key)
        m = (256 if "ctrl" in mods else 0) | (512 if "shift" in mods else 0) | (2048 if "alt" in mods else 0) \
            | (4096 if "meta" in mods else 0)
        if not m & (256 | 4096):
            raise RuntimeError("الاختصار على Mac يحتاج ⌘ أو ⌃")
        carbon = C.cdll.LoadLibrary("/System/Library/Frameworks/Carbon.framework/Carbon")

        class EventTypeSpec(C.Structure):
            _fields_ = [("eventClass", C.c_uint32), ("eventKind", C.c_uint32)]

        class EventHotKeyID(C.Structure):
            _fields_ = [("signature", C.c_uint32), ("id", C.c_uint32)]

        def fourcc(s):
            return (ord(s[0]) << 24) | (ord(s[1]) << 16) | (ord(s[2]) << 8) | ord(s[3])
        carbon.GetApplicationEventTarget.restype = C.c_void_p
        target = carbon.GetApplicationEventTarget()
        if GlobalHotkey._mac_handler is None:
            HANDLER = C.CFUNCTYPE(C.c_int32, C.c_void_p, C.c_void_p, C.c_void_p)

            def _h(_call, _ev, _ud):
                f = GlobalHotkey._mac_cb[0]
                try:  # أكثر من اختصار (الترجمة + المناطق): رقم الاختصار من الحدث نفسه
                    hk = EventHotKeyID()
                    carbon.GetEventParameter.argtypes = [C.c_void_p, C.c_uint32, C.c_uint32, C.c_void_p, C.c_uint32,
                                                         C.c_void_p, C.c_void_p]
                    if carbon.GetEventParameter(_ev, fourcc("----"), fourcc("hkid"), None, C.sizeof(hk), None,
                                                C.byref(hk)) == 0:
                        f = GlobalHotkey._mac_cbs.get(hk.id, f)
                except Exception:  # noqa
                    pass
                if f:
                    try:
                        f()
                    except Exception:  # noqa
                        pass
                return 0
            GlobalHotkey._mac_handler = HANDLER(_h)
            spec = EventTypeSpec(fourcc("keyb"), 5)  # kEventHotKeyPressed
            carbon.InstallEventHandler.argtypes = [C.c_void_p, HANDLER, C.c_uint32, C.POINTER(EventTypeSpec),
                                                   C.c_void_p, C.c_void_p]
            st = carbon.InstallEventHandler(target, GlobalHotkey._mac_handler, 1, C.byref(spec), None, None)
            if st != 0:
                GlobalHotkey._mac_handler = None
                raise RuntimeError("تعذر تسجيل الاختصار (%d)" % st)
        carbon.RegisterEventHotKey.argtypes = [C.c_uint32, C.c_uint32, EventHotKeyID, C.c_void_p, C.c_uint32,
                                               C.POINTER(C.c_void_p)]
        ref = C.c_void_p()
        GlobalHotkey._mac_next[0] += 1
        hid = GlobalHotkey._mac_next[0]
        st = carbon.RegisterEventHotKey(vk, m, EventHotKeyID(fourcc("GAar"), hid), target, 0, C.byref(ref))
        if st != 0:
            raise RuntimeError("الاختصار مستخدم في برنامج آخر (%d)" % st)
        self._ref = ref.value
        self._hid = hid
        GlobalHotkey._mac_cbs[hid] = self.cb
        if hid == 1 or GlobalHotkey._mac_cb[0] is None:
            GlobalHotkey._mac_cb[0] = self.cb

    # ---- ويندوز: RegisterHotKey في خيط له حلقة رسائله ----
    def _start_win(self, mods, key):
        import ctypes
        from ctypes import wintypes as W
        k = key.upper()
        if len(k) == 1 and k.isalnum():
            vk = ord(k)
        elif re.fullmatch(r"F([1-9]|1[0-9]|2[0-4])", k):
            vk = 0x6F + int(k[1:])
        elif k == "SPACE":
            vk = 0x20
        else:
            raise RuntimeError("المفتاح «%s» غير مدعوم في الاختصار" % key)
        m = (2 if "ctrl" in mods else 0) | (1 if "alt" in mods else 0) | (4 if "shift" in mods else 0) \
            | (8 if "meta" in mods else 0) | 0x4000
        res = {}
        ready = threading.Event()

        def loop():
            u = ctypes.windll.user32
            self._tid = ctypes.windll.kernel32.GetCurrentThreadId()
            res["ok"] = bool(u.RegisterHotKey(None, 0xA7A7, m, vk))
            ready.set()
            if not res["ok"]:
                return
            msg = W.MSG()
            while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == 0x0312:  # WM_HOTKEY
                    self.cb()
            u.UnregisterHotKey(None, 0xA7A7)
        threading.Thread(target=loop, daemon=True).start()
        ready.wait(3)
        if not res.get("ok"):
            raise RuntimeError("الاختصار مستخدم في برنامج آخر")

    # ---- لينكس X11: XGrabKey على اتصال خاص في خيط ----
    def _start_x11(self, mods, key):
        import ctypes
        import ctypes.util
        C = ctypes
        x = C.cdll.LoadLibrary(C.util.find_library("X11") or "libX11.so.6")
        x.XOpenDisplay.restype = C.c_void_p
        x.XOpenDisplay.argtypes = [C.c_char_p]
        x.XDefaultRootWindow.restype = C.c_ulong
        x.XDefaultRootWindow.argtypes = [C.c_void_p]
        x.XStringToKeysym.restype = C.c_ulong
        x.XStringToKeysym.argtypes = [C.c_char_p]
        x.XKeysymToKeycode.restype = C.c_ubyte
        x.XKeysymToKeycode.argtypes = [C.c_void_p, C.c_ulong]
        x.XGrabKey.argtypes = [C.c_void_p, C.c_int, C.c_uint, C.c_ulong, C.c_int, C.c_int, C.c_int]
        x.XUngrabKey.argtypes = [C.c_void_p, C.c_int, C.c_uint, C.c_ulong]
        x.XPending.argtypes = [C.c_void_p]
        x.XNextEvent.argtypes = [C.c_void_p, C.c_void_p]
        x.XSync.argtypes = [C.c_void_p, C.c_int]
        x.XCloseDisplay.argtypes = [C.c_void_p]
        _X11.ignore_errors(x)
        d = x.XOpenDisplay(None)
        if not d:
            raise RuntimeError("الاختصار العام يحتاج جلسة X11 (استخدم زر يد التحكم أو الزر داخل البرنامج)")
        name = key if len(key) > 1 else key.lower()
        ks = x.XStringToKeysym({"SPACE": "space"}.get(key.upper(), name).encode())
        kc = x.XKeysymToKeycode(d, ks) if ks else 0
        if not kc:
            x.XCloseDisplay(d)
            raise RuntimeError("المفتاح «%s» غير مدعوم في الاختصار" % key)
        root = x.XDefaultRootWindow(d)
        m = (4 if "ctrl" in mods else 0) | (8 if "alt" in mods else 0) | (1 if "shift" in mods else 0) \
            | (64 if "meta" in mods else 0)
        variants = [m, m | 2, m | 16, m | 2 | 16]  # مع Caps Lock / Num Lock
        for v in variants:
            x.XGrabKey(d, kc, v, root, 1, 1, 1)
        x.XSync(d, 0)

        def loop():
            ev = C.create_string_buffer(256)
            while not self._stop.is_set():
                while x.XPending(d):
                    x.XNextEvent(d, ev)
                    if C.cast(ev, C.POINTER(C.c_int))[0] == 2:  # KeyPress
                        self.cb()
                time.sleep(0.03)
            for v in variants:
                x.XUngrabKey(d, kc, v, root)
            x.XCloseDisplay(d)
        threading.Thread(target=loop, daemon=True).start()


# ---------------- ضبط نافذة الطبقة على مستوى النظام ----------------
class _ObjC:
    """استدعاء Cocoa من بايثون عبر libobjc مباشرة (بلا pyobjc)."""
    _inst = None

    @classmethod
    def get(cls):
        if cls._inst is None:
            cls._inst = cls()
        return cls._inst

    def __init__(self):
        import ctypes
        C = self.C = ctypes
        self.lib = C.cdll.LoadLibrary("/usr/lib/libobjc.A.dylib")
        try:  # Qt يحمّلها عادةً؛ نتأكد كي لا تعود الأصناف فارغة (NSApplication / NSPanel)
            C.cdll.LoadLibrary("/System/Library/Frameworks/AppKit.framework/AppKit")
        except OSError:
            pass
        self.lib.sel_registerName.restype = C.c_void_p
        self.lib.sel_registerName.argtypes = [C.c_char_p]
        self.lib.objc_getClass.restype = C.c_void_p
        self.lib.objc_getClass.argtypes = [C.c_char_p]
        self.addr = C.cast(self.lib.objc_msgSend, C.c_void_p).value

    def cls(self, name):
        return self.C.c_void_p(self.lib.objc_getClass(name.encode()))

    def send(self, obj, sel, restype=None, argtypes=(), *args):
        """restype=None: الدالة لا تعيد شيئاً (void)."""
        C = self.C
        f = C.CFUNCTYPE(restype, C.c_void_p, C.c_void_p, *argtypes)(self.addr)
        return f(obj, self.lib.sel_registerName(sel.encode()), *args)


def mac_overlay_level(layer):
    """مستوى الطبقة: 1000 (شاشة التوقف) يكفي عادةً، وفوق اللعبة نفسها إن حجزت الشاشة (CGShieldingWindowLevel)."""
    return min(max(1000, int(layer or 0) + 1), 2147483630)


def mac_overlay_window(nsview, front_only=False, layer=0):
    """الماك: الطبقة لوحة لا تنشّط البرنامج، في كل المساحات وفوق الألعاب بملء الشاشة.
    front_only: يعيدها للأمام فقط (تُستدعى مع كل لقطة كي لا تختفي خلف اللعبة). layer: مستوى نافذة اللعبة."""
    o = _ObjC.get()
    C = o.C
    win = o.send(C.c_void_p(int(nsview)), "window", C.c_void_p)
    if not win:
        return False
    win = C.c_void_p(win)
    if not front_only:
        # NSPanel بلا تنشيط: عرضها لا يُخرج اللعبة من مساحة ملء الشاشة
        if o.send(win, "isKindOfClass:", C.c_bool, (C.c_void_p,), o.cls("NSPanel")):
            mask = o.send(win, "styleMask", C.c_ulong)
            o.send(win, "setStyleMask:", None, (C.c_ulong,), mask | 128)  # NSWindowStyleMaskNonactivatingPanel
            o.send(win, "setFloatingPanel:", None, (C.c_bool,), True)
            o.send(win, "setBecomesKeyOnlyIfNeeded:", None, (C.c_bool,), True)
        # CanJoinAllSpaces | Stationary | IgnoresCycle | FullScreenAuxiliary | CanJoinAllApplications (13+)
        o.send(win, "setCollectionBehavior:", None, (C.c_ulong,), 1 | 16 | 64 | 256 | (1 << 18))
        o.send(win, "setHidesOnDeactivate:", None, (C.c_bool,), False)
        o.send(win, "setIgnoresMouseEvents:", None, (C.c_bool,), True)
        o.send(win, "setHasShadow:", None, (C.c_bool,), False)
    o.send(win, "setLevel:", None, (C.c_long,), mac_overlay_level(layer))
    o.send(win, "orderFrontRegardless", None)
    return True


def mac_accessory_mode(on):
    """الماك لا يضع نوافذ تطبيق عادي فوق مساحة ملء الشاشة لتطبيق آخر؛ أثناء ترجمة الشاشة يصير البرنامج
    «تطبيقاً مساعداً» (بلا أيقونة في الـ Dock) ثم يعود عادياً عند الإيقاف."""
    try:
        o = _ObjC.get()
        app = o.send(o.cls("NSApplication"), "sharedApplication", o.C.c_void_p)
        if not app:
            return False
        app = o.C.c_void_p(app)
        return bool(o.send(app, "setActivationPolicy:", o.C.c_bool, (o.C.c_long,), 1 if on else 0))
    except Exception:  # noqa
        return False


def win_exclude_capture(hwnd):
    """ويندوز 10 (2004+): الطبقة لا تظهر في لقطات الشاشة، فنصوّر النافذة والطبقة ظاهرة بلا وميض."""
    try:
        import ctypes
        return bool(ctypes.windll.user32.SetWindowDisplayAffinity(int(hwnd), 0x11))  # WDA_EXCLUDEFROMCAPTURE
    except Exception:  # noqa
        return False


def x11_overlay_window(wid):
    """وضع الألعاب في ستيم دك (gamescope) يعرض النافذة التي تحمل هذه الخاصية فوق اللعبة."""
    try:
        _X11.get().set_cardinal(int(wid), "GAMESCOPE_EXTERNAL_OVERLAY", 1)
        return True
    except Exception:  # noqa
        return False


# ---- وضع الألعاب في ستيم دك (gamescope) ----
# لا مدير نوافذ يكتب قائمة النوافذ (فنافذة «اختر اللعبة» كانت فارغة)، وألعاب Proton ترسم صورتها لـ gamescope مباشرة
# فلا يراها التصوير العادي. gamescope ينشر صورة الشاشة كاملة في PipeWire (ما يستخدمه تسجيل Steam)، فنصوّر منها
# بأدوات النظام: pw-dump (أي مصدر فيديو ومقاسه) وgst-launch-1.0 (إطار خام RGB بلا إضافات gstreamer إضافية).
def gamescope_session():
    e = os.environ
    return sys.platform.startswith("linux") and bool(
        "gamescope" in (e.get("XDG_CURRENT_DESKTOP") or "").lower() or e.get("GAMESCOPE_WAYLAND_DISPLAY")
        or e.get("SteamGamepadUI"))


def _disp_norm(d):
    d = (d or "").strip()
    return re.sub(r"\.0$", "", d)


def gamescope_root_display(_cache={}):  # noqa: B006
    """شاشة X «الأولى» في gamescope (حيث Steam): الطبقة الخارجية فوق اللعبة تُؤخذ منها فقط
    (steamcompmgr: externalOverlayWindow = root_ctx->focus.externalOverlayWindow). يعيد ":0" مثلاً أو None."""
    if "v" in _cache:
        return _cache["v"]
    found, fallback = None, None
    for n in range(0, 6):
        name = ":%d" % n
        try:
            x = _X11.on(name)
        except Exception:  # noqa
            continue
        with x.lock:
            sid = x.prop(x.root, "GAMESCOPE_XWAYLAND_SERVER_ID")
            focus = x.prop(x.root, "GAMESCOPE_FOCUSED_APP")
        if sid is not None and sid and sid[0] == 0:
            found = name
            break
        if focus is not None and fallback is None:
            fallback = name
    _cache["v"] = found or fallback
    return _cache["v"]


def gamescope_focused_app(what="GAMESCOPE_FOCUSED_APP"):
    """رقم التطبيق الظاهر في وضع الألعاب (769 = واجهة Steam نفسها)، أو None. what: خاصية أخرى، كالنافذة الظاهرة."""
    d = gamescope_root_display()
    if not d:
        return None
    try:
        x = _X11.on(d)
        with x.lock:
            v = x.prop(x.root, what)
        return v[0] if v else None
    except Exception:  # noqa
        return None


GAMESCOPE_STEAM_APP = 769


def gamescope_own_app(env=None):
    """رقم معرّب الألعاب نفسه في وضع الألعاب (اختصار من خارج Steam)، أو None. اللعبة رقمها غيره."""
    e = os.environ if env is None else env
    for k in ("SteamOverlayGameId", "SteamGameId"):
        v = e.get(k) or ""
        if v.isdigit() and int(v) >> 32:  # الاختصار: رقمه في النصف الأعلى
            return int(v) >> 32
    return None


def gamescope_not_game(own=()):
    """على الشاشة واجهة Steam أو نافذة من نوافذنا (own)، لا لعبة. رقم التطبيق وحده لا يكفي: لعبة شغّلها معرّب الألعاب تحمل
    رقمه هو (تقرير ستيم دك 2026-12-31)."""
    v = gamescope_focused_app()
    return v == GAMESCOPE_STEAM_APP or (
        v is not None and v & 0xFFFFFFFF == gamescope_own_app() and gamescope_focused_app("GAMESCOPE_FOCUSED_WINDOW") in own)


# إشعارات Steam فوق اللعبة في وضع الألعاب: ليست من نصها (تقرير ستيم دك 2026-12-31)
_STEAM_TOAST = re.compile(r"^\W*(?:screenshot taken|battery (?:is )?low(?: \d+ ?%)?|low battery|achievement unlocked|download complete"
                          r"|recording (?:saved|started)|clip saved|controller (?:dis)?connected|(?:\w+ )?is (?:now )?(?:online|playing)"
                          r"|headset (?:dis)?connected)\W*$", re.I)


def drop_steam_toasts(paras, w, h):
    """يحذف إشعار Steam وما كُتب معه (اسم اللعبة تحته): كلها في ركن الشاشة الأيمن الأسفل."""
    hits = [p for p in paras if _STEAM_TOAST.match(p["text"]) and p["x"] > 0.5 * w and p["y"] > 0.6 * h]
    return [p for p in paras if not any(
        p is q or abs(p["x"] - q["x"]) < 3 * q["lh"] and abs(p["y"] - q["y"]) < 2.5 * q["lh"] and not _is_sentence(
            (0, 0, 0, 0, 0, 0, p["text"])) for q in hits)] if hits else paras


def gamescope_overlay_display():
    """الشاشة التي يجب أن تُفتح عليها طبقة الترجمة، إن كانت غير شاشة البرنامج (وإلا None)."""
    if not gamescope_session():
        return None
    root = gamescope_root_display()
    if root and _disp_norm(root) != _disp_norm(os.environ.get("DISPLAY")):
        return root
    return None


def overlay_helper_main(argv):
    """طبقة الترجمة في عملية مستقلة على شاشة gamescope الأولى: تعرض صوراً شفافة يرسمها البرنامج.
    الأوامر على stdin سطراً سطراً: {"img": PNG بترميز base64} أو {"cmd": "quit"}."""
    import base64
    import queue as _q
    from PySide6 import QtCore, QtGui, QtWidgets
    from PySide6.QtCore import Qt
    app = QtWidgets.QApplication([sys.argv[0]])

    class Layer(QtWidgets.QWidget):
        def __init__(self):
            super().__init__(None)
            self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                                | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                                | Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.X11BypassWindowManagerHint)
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self.pm = None
            self.rise = None  # (وقت الصورة، سرعة صعودها، تصحيح مكانها، مدة التصحيح)

        def paintEvent(self, ev):
            if self.pm is None:
                return
            p = QtGui.QPainter(self)
            p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
            if self.rise:
                t0, v, off, ease = self.rise
                dt = max(0.0, min(5.0, time.time() - t0))
                p.translate(0, off * min(1.0, dt / ease) - v * dt)
            p.drawPixmap(self.rect(), self.pm)
            p.end()
    w = Layer()
    w.setGeometry(app.primaryScreen().geometry())
    ok = x11_overlay_window(int(w.winId()))  # قبل الإظهار: gamescope يقرأ الخاصية عند ظهور النافذة
    w.show()
    print(json.dumps({"ready": True, "overlay_prop": ok, "display": os.environ.get("DISPLAY"),
                      "size": [w.width(), w.height()]}), flush=True)
    cmds = _q.Queue()

    def reader():
        for line in sys.stdin:
            try:
                cmds.put(json.loads(line))
            except ValueError:
                pass
        cmds.put({"cmd": "quit"})
    threading.Thread(target=reader, daemon=True).start()

    def poll():
        last = None
        while not cmds.empty():
            c = cmds.get_nowait()
            if c.get("cmd") == "quit":
                app.quit()
                return
            if "img" in c:
                last = c
        if last is not None:
            img = QtGui.QImage.fromData(base64.b64decode(last["img"]), "PNG")
            w.pm = QtGui.QPixmap.fromImage(img) if not img.isNull() else None
            w.rise = tuple(last["rise"]) if last.get("rise") else None
            w.update()
        elif w.rise and w.pm is not None:
            w.update()
        t.setInterval(16 if w.rise else 30)
    t = QtCore.QTimer(w)
    t.timeout.connect(poll)
    t.start(30)
    return app.exec()


def qt_prefer_xcb(env=None):
    """سطح مكتب Wayland (وضع سطح المكتب في ستيم دك صار Wayland): الطبقة الشفافة ومعرفة نافذة اللعبة تحتاج X11.
    ألعاب Proton نوافذ X11 (XWayland)، فنشغّل واجهة البرنامج عبر XWayland أيضاً حين يتوفر DISPLAY.
    يعيد قيمة QT_QPA_PLATFORM المقترحة أو None (لا نغيّر اختيار المستخدم ولا وضع الألعاب)."""
    e = os.environ if env is None else env
    if not sys.platform.startswith("linux") or e.get("QT_QPA_PLATFORM") or e.get("ARABIZER_QT_WAYLAND"):
        return None
    wl = (e.get("XDG_SESSION_TYPE") or "").lower() == "wayland" or bool(e.get("WAYLAND_DISPLAY"))
    gs = "gamescope" in (e.get("XDG_CURRENT_DESKTOP") or "").lower() or bool(e.get("GAMESCOPE_WAYLAND_DISPLAY"))
    if wl and e.get("DISPLAY") and not gs:
        return "xcb;wayland"  # إن تعذّرت إضافة xcb يرجع Qt إلى wayland بدل أن يتوقف البرنامج
    return None


def _sys_bin_env():
    """بيئة لأدوات النظام: بلا مكتبات بايثون/Qt المرفقة مع البرنامج (تُفسد gst-launch وpw-dump)."""
    env = dict(os.environ)
    for k in ("LD_LIBRARY_PATH", "LD_PRELOAD", "PYTHONHOME", "PYTHONPATH", "GST_PLUGIN_PATH",
              "GST_PLUGIN_SYSTEM_PATH", "GST_PLUGIN_SCANNER", "GIO_MODULE_DIR", "QT_PLUGIN_PATH"):
        env.pop(k, None)
    return env


def gamescope_pick_node(nodes):
    """من مخرجات pw-dump: (رقم المصدر، عرض، ارتفاع) لصورة gamescope (أو أول مصدر فيديو)، أو None."""
    best = None
    for n in nodes or []:
        info = n.get("info") or {}
        props = info.get("props") or {}
        if props.get("media.class") != "Video/Source":
            continue
        w = h = 0
        for fmt in (info.get("params") or {}).get("EnumFormat") or []:
            sz = fmt.get("size") or {}
            if isinstance(sz, dict) and sz.get("width") and sz.get("height"):
                w, h = int(sz["width"]), int(sz["height"])
                break
        cand = (int(n.get("id") or 0), w, h)
        if props.get("node.name") == "gamescope":
            return cand
        best = best or cand
    return best


def gamescope_node():
    import subprocess
    out = subprocess.run(["pw-dump"], capture_output=True, timeout=5, env=_sys_bin_env()).stdout
    return gamescope_pick_node(json.loads(out.decode("utf-8", "replace") or "[]"))


def gamescope_last_frame(raw, w, h):
    """آخر إطار كامل من دفق RGB خام (صفوف gstreamer مبطّنة لمضاعف 4 بايت): (بايتات، سطر بالبايت)."""
    stride = (w * 3 + 3) & ~3
    size = stride * h
    if w <= 0 or h <= 0 or len(raw) < size:
        raise RuntimeError("صورة gamescope ناقصة (%d بايت، المتوقع %d)" % (len(raw), size))
    n = len(raw) // size
    return raw[(n - 1) * size:n * size], stride


def gamescope_capture(node=None, frames=3, timeout=8):
    """إطار من شاشة وضع الألعاب: (بايتات RGB، عرض، ارتفاع، سطر). أول الإطارات قد يكون أسود فنأخذ آخرها."""
    import subprocess
    node = node or gamescope_node()
    if not node or not node[1]:
        raise RuntimeError("لم أجد صورة gamescope في PipeWire")
    pid, w, h = node
    cmd = ["gst-launch-1.0", "-q", "pipewiresrc", "path=%d" % pid, "do-timestamp=true", "num-buffers=%d" % frames,
           "!", "videoconvert", "!", "videoscale", "!", "video/x-raw,format=RGB,width=%d,height=%d" % (w, h),
           "!", "fdsink", "fd=1"]
    r = subprocess.run(cmd, capture_output=True, timeout=timeout, env=_sys_bin_env())
    if r.returncode != 0 or not r.stdout:
        raise RuntimeError("gst-launch-1.0 (%d): %s" % (r.returncode, r.stderr.decode("utf-8", "replace")[-300:]))
    data, stride = gamescope_last_frame(r.stdout, w, h)
    return data, w, h, stride


def screen_log(msg):
    """سجل توقيتات ترجمة الشاشة (يُرفق في التقارير): أين يذهب الوقت؟ القراءة أم الترجمة."""
    try:
        d = os.path.join(CACHE_DIR, "logs")
        os.makedirs(d, exist_ok=True)
        fp = os.path.join(d, "screen.log")
        if os.path.isfile(fp) and os.path.getsize(fp) > 300000:
            os.replace(fp, fp + ".old")
        with open(fp, "a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S ") + msg + "\n")
    except Exception:  # noqa
        pass
