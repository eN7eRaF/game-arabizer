# @arabizer-part indent=0
# ---------------------------------------------------------------------------
# إضافات RPG Maker المعمّاة: اسم عام واحد في ملفين
# ---------------------------------------------------------------------------
# أدوات التعمية (obfuscator.io) تعطي دوالها المساعدة أسماء عشوائية مثل _0x4c1e وتتركها في أعلى الملف. كل إضافات
# RPG Maker تُحمَّل في صفحة واحدة، فأعلى الملف = اسم عام. إن خرج الاسم نفسه في ملفين طغى اللاحق على السابق:
# في False Idylls (نسخة الماك) صار VisuMZ_0_CoreEngine ينادي مفكّك Norz_TimeAndChapter بدل قائمة نصوصه، فتوقفت
# اللعبة عند الفتح بـ «reading 'charAt'». وإن كان التعريف const أو let أو class رفض المحرك الملف اللاحق كله.
# هذه الأسماء خاصة بملفها (لا ملف آخر يعرفها)، فإعادة تسمية المكرر داخل الملف اللاحق لا تغيّر عمله.
_JS_HELPER = r"_0x[0-9a-f]{3,}"
_JS_TOP_TOKEN = re.compile(
    r"//[^\n]*|/\*.*?\*/"
    r"|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`"
    r"|(?<=[(,=:\[!&|?{};+\-*%<>~^])\s*/(?![/*])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/[a-z]*"
    r"|\b(function|var|let|const|class)\b\s*\*?\s*(" + _JS_HELPER + r")?\b"
    r"|[{}()\[\],;]", re.S)
_JS_NEXT_NAME = re.compile(r"\s*(" + _JS_HELPER + r")\b(?=\s*[=,;])")


def js_top_level_names(text):
    """الأسماء المعمّاة (_0x…) المعرَّفة في أعلى ملف JavaScript (خارج كل دالة وقوس): هي التي تصير أسماء عامة."""
    names, depth, in_list = [], 0, False
    for m in _JS_TOP_TOKEN.finditer(text):
        tok = m.group(0)
        if m.group(1):
            if depth == 0:
                if m.group(2):
                    names.append(m.group(2))
                in_list = m.group(1) in ("var", "let", "const")  # const a=1,b=2: كل ما بعد الفاصلة تعريف أيضاً
            continue
        if tok in ("{", "(", "["):
            depth += 1
        elif tok in ("}", ")", "]"):
            depth = max(0, depth - 1)
        elif depth == 0 and tok == ";":
            in_list = False
        elif depth == 0 and tok == "," and in_list:
            nx = _JS_NEXT_NAME.match(text, m.end())
            if nx:
                names.append(nx.group(1))
    return names


def _rpgm_active_plugins(js_dir):
    """ملفات الإضافات المفعّلة بترتيب تحميلها (من plugins.js)."""
    try:
        with open(os.path.join(js_dir, "plugins.js"), encoding="utf-8", errors="replace") as f:
            t = f.read()
    except OSError:
        return []
    out = []
    for name in re.findall(r'"name"\s*:\s*"([^"\\]+)"\s*,\s*"status"\s*:\s*true', t):
        p = os.path.join(js_dir, "plugins", name + ".js")
        if os.path.isfile(p) and p not in out:
            out.append(p)
    return out


def rpgm_fix_helper_collisions(js_dir, log=None):
    """يعيد تسمية كل اسم معمّى عام تكرر في إضافة لاحقة (نسخة الأصل بجانبها .arabizer_orig).
    يعيد [(الملف، الاسم القديم، الجديد، الملف الذي سبق إليه)]؛ قائمة فارغة = لا تكرار (وهو الغالب)."""
    texts, owner, done = {}, {}, []
    for p in _rpgm_active_plugins(js_dir):
        try:
            with open(p, "rb") as f:
                t = f.read().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if "_0x" in t:
            texts[p] = t
    taken = set()
    for t in texts.values():
        taken.update(re.findall(_JS_HELPER + r"\w*", t))
    for p, t in texts.items():
        clash = []
        for name in dict.fromkeys(js_top_level_names(t)):
            if name in owner:
                clash.append(name)
            else:
                owner[name] = p
        if not clash:
            continue
        new_t, renamed = t, []
        for name in clash:
            new, k = name + "_b", 0
            while new in taken:
                k += 1
                new = "%s_b%d" % (name, k)
            taken.add(new)
            # الاسم كاملاً حيث يُستعمل متغيراً (لا خاصية بعد نقطة؛ «...الاسم» نشر وليس خاصية)
            new_t = re.sub(r"(?<![\w$])(?:(?<!\.)|(?<=\.\.\.))" + re.escape(name) + r"(?![\w$])", new, new_t)
            renamed.append((os.path.basename(p), name, new, os.path.basename(owner[name])))
        try:
            if not os.path.exists(p + ".arabizer_orig"):
                with open(p + ".arabizer_orig", "wb") as f:
                    f.write(t.encode("utf-8"))
            with open(p + ".tmp", "wb") as f:
                f.write(new_t.encode("utf-8"))
            os.replace(p + ".tmp", p)
        except OSError as e:
            if log:
                log("تعذر إصلاح تكرار أسماء الإضافة %s: %s" % (os.path.basename(p), e))
            continue
        done.extend(renamed)
        if log:
            for fn, old, new, other in renamed:
                log("إضافة %s: الاسم %s مكرر مع %s، صار %s" % (fn, old, other, new))
    return done
