# @arabizer-part indent=0
# =====================================================================
# 1) تشكيل الحروف العربية (Reshaper)
# =====================================================================
# (isolated, final, initial, medial) — حرف بشكلين = يتصل من اليمين فقط
_FORMS = {
    "\u0621": ("\uFE80",),
    "\u0622": ("\uFE81", "\uFE82"), "\u0623": ("\uFE83", "\uFE84"),
    "\u0624": ("\uFE85", "\uFE86"), "\u0625": ("\uFE87", "\uFE88"),
    "\u0626": ("\uFE89", "\uFE8A", "\uFE8B", "\uFE8C"),
    "\u0627": ("\uFE8D", "\uFE8E"),
    "\u0628": ("\uFE8F", "\uFE90", "\uFE91", "\uFE92"),
    "\u0629": ("\uFE93", "\uFE94"),
    "\u062A": ("\uFE95", "\uFE96", "\uFE97", "\uFE98"),
    "\u062B": ("\uFE99", "\uFE9A", "\uFE9B", "\uFE9C"),
    "\u062C": ("\uFE9D", "\uFE9E", "\uFE9F", "\uFEA0"),
    "\u062D": ("\uFEA1", "\uFEA2", "\uFEA3", "\uFEA4"),
    "\u062E": ("\uFEA5", "\uFEA6", "\uFEA7", "\uFEA8"),
    "\u062F": ("\uFEA9", "\uFEAA"), "\u0630": ("\uFEAB", "\uFEAC"),
    "\u0631": ("\uFEAD", "\uFEAE"), "\u0632": ("\uFEAF", "\uFEB0"),
    "\u0633": ("\uFEB1", "\uFEB2", "\uFEB3", "\uFEB4"),
    "\u0634": ("\uFEB5", "\uFEB6", "\uFEB7", "\uFEB8"),
    "\u0635": ("\uFEB9", "\uFEBA", "\uFEBB", "\uFEBC"),
    "\u0636": ("\uFEBD", "\uFEBE", "\uFEBF", "\uFEC0"),
    "\u0637": ("\uFEC1", "\uFEC2", "\uFEC3", "\uFEC4"),
    "\u0638": ("\uFEC5", "\uFEC6", "\uFEC7", "\uFEC8"),
    "\u0639": ("\uFEC9", "\uFECA", "\uFECB", "\uFECC"),
    "\u063A": ("\uFECD", "\uFECE", "\uFECF", "\uFED0"),
    "\u0641": ("\uFED1", "\uFED2", "\uFED3", "\uFED4"),
    "\u0642": ("\uFED5", "\uFED6", "\uFED7", "\uFED8"),
    "\u0643": ("\uFED9", "\uFEDA", "\uFEDB", "\uFEDC"),
    "\u0644": ("\uFEDD", "\uFEDE", "\uFEDF", "\uFEE0"),
    "\u0645": ("\uFEE1", "\uFEE2", "\uFEE3", "\uFEE4"),
    "\u0646": ("\uFEE5", "\uFEE6", "\uFEE7", "\uFEE8"),
    "\u0647": ("\uFEE9", "\uFEEA", "\uFEEB", "\uFEEC"),
    "\u0648": ("\uFEED", "\uFEEE"),
    "\u0649": ("\uFEEF", "\uFEF0"),
    "\u064A": ("\uFEF1", "\uFEF2", "\uFEF3", "\uFEF4"),
    # فارسي / أردو
    "\u067E": ("\uFB56", "\uFB57", "\uFB58", "\uFB59"),
    "\u0686": ("\uFB7A", "\uFB7B", "\uFB7C", "\uFB7D"),
    "\u0698": ("\uFB8A", "\uFB8B"),
    "\u06A9": ("\uFB8E", "\uFB8F", "\uFB90", "\uFB91"),
    "\u06AF": ("\uFB92", "\uFB93", "\uFB94", "\uFB95"),
    "\u06CC": ("\uFBFC", "\uFBFD", "\uFBFE", "\uFBFF"),
}
_LAM_ALEF = {  # (isolated, final)
    "\u0622": ("\uFEF5", "\uFEF6"), "\u0623": ("\uFEF7", "\uFEF8"),
    "\u0625": ("\uFEF9", "\uFEFA"), "\u0627": ("\uFEFB", "\uFEFC"),
}
_TATWEEL = "\u0640"


def _is_harakah(c):
    o = ord(c)
    return 0x064B <= o <= 0x065F or o == 0x0670 or 0x06D6 <= o <= 0x06ED


def _joins_next(c):  # هل يتصل بالحرف الذي بعده
    return c == _TATWEEL or (c in _FORMS and len(_FORMS[c]) == 4)


def _joins_prev(c):  # هل يقبل الاتصال بالحرف الذي قبله
    return c == _TATWEEL or (c in _FORMS and len(_FORMS[c]) >= 2)


def reshape(s, strip_harakat=False):
    """يحوّل الحروف العربية إلى أشكالها المتصلة (Presentation Forms)."""
    out, n, i = [], len(s), 0
    while i < n:
        c = s[i]
        if _is_harakah(c):
            if not strip_harakat:
                out.append(c)
            i += 1
            continue
        if c not in _FORMS:
            out.append(c)
            i += 1
            continue
        j = i - 1
        while j >= 0 and _is_harakah(s[j]):
            j -= 1
        prev = s[j] if j >= 0 else None
        k = i + 1
        while k < n and _is_harakah(s[k]):
            k += 1
        nxt = s[k] if k < n else None
        connect_prev = prev is not None and _joins_next(prev)
        if c == "\u0644" and nxt in _LAM_ALEF:  # لا
            iso, fin = _LAM_ALEF[nxt]
            out.append(fin if connect_prev else iso)
            if not strip_harakat:
                out.extend(s[i + 1:k])
            i = k + 1
            continue
        f = _FORMS[c]
        jp = connect_prev and _joins_prev(c)
        jn = _joins_next(c) and nxt is not None and _joins_prev(nxt)
        if jp and jn:
            out.append(f[3])
        elif jp:
            out.append(f[1])
        elif jn:
            out.append(f[2])
        else:
            out.append(f[0])
        i += 1
    return "".join(out)


# =====================================================================
# 2) حماية الوسوم والمتغيرات
# =====================================================================
TOKEN_RE = re.compile(r"""(
    <<.*?>>                            # QSP: <<$var>>
  |
    \\[A-Za-z]{1,8}\d{0,3}\[[^\]\n]*\]  # RPG Maker: \C[2] \N[1] \FS[24] \F1[صورة] \MV2[150] — WOLF: \cself[8] \space[0]
  | \\(?![nrt]<)[A-Za-z]{1,8}\d{0,3}<[^<>\n]{0,80}>   # RPG Maker: \N<الاسم> كتلة واحدة (وليس \n<b>: سطر ثم وسم)
  | \\[{}\\.|!><^$G]                   # RPG Maker: \. \| \! \{ \}
  | \\[nrt]                            # هروب حرفي \n
  | \\[A-Za-z]{2,8}(?![A-Za-z\[])       # رموز إضافات RPG Maker بلا أقواس: \dac \fb \fi
  | <[^<>\n]{1,120}>                   # وسوم HTML / TextMeshPro / Unity rich text
  | \{[^{}\n]{0,80}\}                  # {0} {name} {b} (Ren'Py, C#, Godot)
  | \[/?[A-Za-z_](?:[\w!:\#=\-]|\.(?=\w))*(?:\([^\[\]\n]*\)[\w.!:]*)?\]   # [var] [b] [p.name] [gender('he','she')]
  | [\[\]]                           # أقواس مفردة حول جمل الحوار: [النص] تبقى في مكانها
  | %\([A-Za-z_]\w*\)[-+0\#]*\d*(?:\.\d+)?[sdifr]      # Ren'Py القديم وبايثون: %(name)s
  | %(?:\d+\$)?[-+ 0\#]*\d*(?:\.\d+)?[sdifuxXeEgGcp@%]   # printf
  | \$\{?[A-Za-z_]\w*\}?               # $var ${var}
  | &[a-zA-Z]+;|&\#\d+;                # كيانات HTML
)""", re.X)

ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")


def has_arabic(s):
    return bool(ARABIC_RE.search(s or ""))


def _qsp_subst_spans(text):
    """مقاطع <<...>> كاملة مع ما بداخلها من <<...>> متداخلة (TOKEN_RE وحده يقطعها عند أول >>)."""
    spans, i, n = [], 0, len(text or "")
    while True:
        a = text.find("<<", i)
        if a < 0:
            break
        depth, j = 0, a
        while j < n - 1:
            if text.startswith("<<", j):
                depth += 1
                j += 2
            elif text.startswith(">>", j):
                depth -= 1
                j += 2
                if depth == 0:
                    break
            else:
                j += 1
        if depth != 0:
            break
        spans.append((a, j))
        i = j
    return spans


# وسم HTML بخصائص مهما طال (روابط exec: في QSP، صور، ...): لا يُترجم شيء بداخله
_LONG_TAG_RE = re.compile(r"<[A-Za-z][\w-]*\s[^<>]*?=[^<>]*>")


def protect(text):
    toks = []

    def rep(m):
        toks.append(m.group(0))
        return "⟦%d⟧" % (len(toks) - 1)
    if "<<" in text:
        out, last = [], 0
        for a, b in _qsp_subst_spans(text):
            out.append(text[last:a])
            toks.append(text[a:b])
            out.append("⟦%d⟧" % (len(toks) - 1))
            last = b
        out.append(text[last:])
        text = "".join(out)
    if "=" in text and "<" in text:
        text = _LONG_TAG_RE.sub(rep, text)
    return TOKEN_RE.sub(rep, text), toks


# رموز إضافات RPG Maker بقوس معاملها اسم ملف أو رقم: \picture[fasttravel_1] (SRD_PictureChoices)، \cself[8] ...
# (3 أحرف فأكثر: \N[2] و\C[3] قد تُكتب كلمةً قبل الترجمة عمداً — expand_actor_codes)
# ورموز فيها رقم أو <..>: \F1[صورة] \MV2[150] \N<الاسم> (تقرير Miyuki-san: ظهرت «N<Miyuki>1[150]» في أول الحوار)
_PLUGIN_CODE_RE = re.compile(r"\\[A-Za-z]{3,8}\[[^\]\n]*\]|\\[A-Za-z]{1,8}\d{1,3}\[[^\]\n]*\]"
                             r"|\\(?![nrt]<)[A-Za-z]{1,8}\d{0,3}<[^<>\n]{0,80}>")


def code_intact(src, tr):
    """هل بقيت أجزاء الكود في الترجمة كما هي؟ (<<...>> وروابط href ورموز الإضافات) — وإلا فالترجمة قد تعطل اللعبة."""
    if not src or not tr:
        return True
    if "\\" in src:  # تقرير Island Saga: «\picture[fasttravel_1]» صار «صورة[fasttravel_1]» فظهر النص بدل صورة الخيار
        for c in set(_PLUGIN_CODE_RE.findall(src)):
            if tr.count(c) < src.count(c):
                return False
    if "<<" not in src and "href=" not in src:
        return True
    for a, b in _qsp_subst_spans(src):
        if tr.count(src[a:b]) < src.count(src[a:b]):
            return False
    for h in re.findall(r"""href\s*=\s*("[^"]*"|'[^']*')""", src):
        if h not in tr:
            return False
    return True


# قوس حماية بقي في الرد وليس رقم وسم ولا مسرد (⟦G1⟧ يُفك بعده): «ضعيف⟦weak⟧» ظهرت مربعين في Loren
_STRAY_TOKEN = re.compile(r"⟦(?!\s*G\s*\d+\s*⟧)")


def restore_tokens(text, toks):
    found = set()

    def rep(m):
        i = int(m.group(1))
        if i < len(toks):
            found.add(i)
            return toks[i]
        return m.group(0)
    out = text
    for _ in range(4):  # وسم محمي قد يحوي وسماً محمياً آخر (رابط فيه <<...>>)
        new = re.sub(r"⟦\s*(\d+)\s*⟧", rep, out)
        if new == out:
            break
        out = new
    if len(found) != len(toks) or _STRAY_TOKEN.search(out):
        return None
    return out


# =====================================================================
# 3) الاتجاه (Bidi) — تحويل إلى الترتيب المرئي للمحركات التي لا تدعم RTL
# =====================================================================
_MIRROR = {"(": ")", ")": "(", "[": "]", "]": "[", "{": "}", "}": "{",
           "<": ">", ">": "<", "«": "»", "»": "«",
           "\uE000": "\uE001", "\uE001": "\uE000"}  # قوسان يراهما اللاعب حيث «[» و«]» عند TOKEN_RE رمز (wolf_live.py)
_TAG_RE = re.compile(r"^(?:<(/?)([A-Za-z][\w-]*)|\{(/?)([A-Za-z]\w*)|\[(/?)([A-Za-z]\w*))")


def _char_class(c):
    o = ord(c)
    if 0x0660 <= o <= 0x0669 or 0x06F0 <= o <= 0x06F9 or c.isdigit():
        return "N"
    if (0x0590 <= o <= 0x08FF) or (0xFB1D <= o <= 0xFDFF) or (0xFE70 <= o <= 0xFEFF):
        return "R"
    if c.isalpha():
        return "L"
    return "O"  # محايد: مسافات وعلامات ترقيم


def _visual_line(line):
    if not has_arabic(line):
        return line
    # تقسيم إلى قطع: وسوم محمية + أحرف
    pieces = []  # (cls, text, is_token)
    pos = 0
    for m in TOKEN_RE.finditer(line):
        for ch in line[pos:m.start()]:
            pieces.append([_char_class(ch), ch, False])
        pieces.append(["L", m.group(0), True])
        pos = m.end()
    for ch in line[pos:]:
        pieces.append([_char_class(ch), ch, False])
    # الأرقام مع فواصلها (3.5 / 10:30)
    for i in range(1, len(pieces) - 1):
        if pieces[i][0] == "O" and pieces[i][1] in ".,:/" and pieces[i - 1][0] == "N" and pieces[i + 1][0] == "N":
            pieces[i][0] = "N"
    # التشكيل يتبع الحرف الذي قبله
    for i, p in enumerate(pieces):
        if not p[2] and _is_harakah(p[1]):
            p[0] = pieces[i - 1][0] if i > 0 else "R"
    # حلّ المحايدات: بين قطعتين LTR تصبح LTR، وإلا RTL
    n = len(pieces)
    i = 0
    while i < n:
        if pieces[i][0] == "O":
            j = i
            while j < n and pieces[j][0] == "O":
                j += 1
            left = pieces[i - 1][0] if i > 0 else "R"
            right = pieces[j][0] if j < n else "R"
            cls = "L" if left in "LN" and right in "LN" else "R"
            for k in range(i, j):
                pieces[k][0] = cls
            i = j
        else:
            i += 1
    # تجميع في كتل
    blocks = []
    for cls, txt, tok in pieces:
        kind = "R" if cls == "R" else "L"
        if blocks and blocks[-1][0] == kind:
            blocks[-1][1].append((txt, tok))
        else:
            blocks.append([kind, [(txt, tok)]])
    visual = []
    for kind, items in reversed(blocks):
        if kind == "L":
            visual.extend(items)
        else:
            clusters = []
            for txt, tok in items:
                if not tok and _is_harakah(txt) and clusters:
                    clusters[-1][0] += txt
                else:
                    clusters.append([txt, tok])
            for txt, tok in reversed(clusters):
                if not tok and len(txt) == 1:
                    txt = _MIRROR.get(txt, txt)
                visual.append((txt, tok))
    # إصلاح أزواج الوسوم المعكوسة: </b>..<b>  ->  <b>..</b>
    visual = [list(v) for v in visual]
    stack = []
    for idx, (txt, tok) in enumerate(visual):
        if not tok:
            continue
        m = _TAG_RE.match(txt)
        if not m:
            continue
        g = m.groups()
        slash = g[0] if g[1] else (g[2] if g[3] else g[4])
        name = (g[1] or g[3] or g[5] or "").lower()
        if slash:
            stack.append((name, idx))
        else:
            for s in range(len(stack) - 1, -1, -1):
                if stack[s][0] == name:
                    j = stack.pop(s)[1]
                    visual[idx][0], visual[j][0] = visual[j][0], visual[idx][0]
                    break
    return "".join(t for t, _ in visual)


def _visible_len(s):
    return len(TOKEN_RE.sub("", s))


def _wrap(line, width):
    words, lines, cur = line.split(" "), [], ""
    for w in words:
        cand = (cur + " " + w) if cur else w
        if cur and _visible_len(cand) > width:
            lines.append(cur)
            cur = w
        else:
            cur = cand
    lines.append(cur)
    return lines


MODES = {
    "reshape_reverse": "ربط الحروف + عكس الاتجاه (محركات بلا دعم عربي)",
    "reshape": "ربط الحروف فقط (المحرك يدعم الاتجاه)",
    "none": "بدون معالجة (المحرك يدعم العربية كاملة)",
    "reshape_reverse_lro": "ربط + عكس + تثبيت الاتجاه (RPG Maker / محركات المتصفح)",
}
LRO = "\u202D"


DIALOG_WRAP_RE = re.compile(r"^(\s*(?:\[[^\[\]\n]{1,40}\]\s*:\s*)?\[)([^\[\]\n]*)(\]\s*)$")
def _has_words(s):
    """نص فيه كلمات حقيقية خارج الرموز المحمية (يستحق الترجمة)."""
    return bool(re.search(r"[A-Za-z\u00C0-\u024F\u0400-\u04FF\u3040-\u30FF\u4E00-\u9FFF]{2,}", TOKEN_RE.sub(" ", s or "")))


COLOR_RE = re.compile(r"\\[Cc]\[(\d+)\]")


def _visual_edges(s):
    """جزء بلا عربية وسط سطر عربي: رموز طرفيه تتبع السطر، فـ «: 1000G» بعد «المال» تُرسم «1000G :» والنقطتان بجانب الكلمة."""
    a, b = 0, len(s)
    tok = [m.span() for m in TOKEN_RE.finditer(s)]
    while a < b and _char_class(s[a]) == "O" and not any(x <= a < y for x, y in tok):
        a += 1
    while b > a and _char_class(s[b - 1]) == "O" and not any(x < b <= y for x, y in tok):
        b -= 1

    def turn(t):
        return "".join(_MIRROR.get(c, c) for c in reversed(t))
    return turn(s[b:]) + s[a:b] + turn(s[:a])


def _visual_colored(line, lead=""):
    """عكس سطر فيه ألوان (\\C[n] في RPG Maker، \\c[n] في WOLF) مع إبقاء كل لون على كلماته بعد العكس.
    الرمز يُكتب بالحرف الذي كتبته اللعبة: WOLF لا يفهم الحرف الكبير فيعرضه نصاً."""
    m0 = None
    for m0 in COLOR_RE.finditer(lead or ""):
        pass
    base = m0.group(1) if m0 else None  # اللون الموروث في أول السطر
    first = m0 or COLOR_RE.search(line)
    code = "\\%s[%%s]" % (first.group(0)[1] if first else "C")
    segs, cur, pos = [], base, 0
    for m in COLOR_RE.finditer(line):
        segs.append((cur, line[pos:m.start()]))
        cur, pos = m.group(1), m.end()
    segs.append((cur, line[pos:]))
    final = cur
    out, shown = [], base
    for color, txt in reversed(segs):
        if not txt:
            continue
        want = color if color is not None else (base or "0")
        if want != shown:
            out.append(code % want)
            shown = want
        out.append(_visual_line(txt) if has_arabic(txt) else _visual_edges(txt))
    if final is not None and final != shown:
        out.append(code % final)  # نعيد اللون الذي يتوقعه ما بعد السطر
    return "".join(out)


# رمز يحل محله كلام يراه اللاعب (اسم الممثل أو رقم) لا تنسيق: مكانه يتبع ترتيب الجملة كأي كلمة («\\N[1]، ادعُ» ظهرت «بروتاج» في آخرها)
_SHOWN_TOKEN = re.compile(r"\\(?:[NnPpVv]|c?self|[vsucn]db|sys)\[|\{\d+[^{}]*\}$|%(?:\d+\$)?[sdif]$")


# \nl< و\nc< و\nr<: صندوق الاسم يساراً ووسطاً ويميناً (Yanfly وDrill). بعد «n» وسم معروف (\nl<b>) = سطر جديد
_LIT_NL = re.compile(r"\\n(?![<\[]|[clrCLR]<(?!/?(?:b|i|u|s|color|size)\b))")


def row_wrap(src, wrap, joined=False):
    """طول السطر لنص RPG Maker: لعبة عرضت سطراً من 55 حرفاً عندها مكان له، فلا يُقسم العربي عند 40 (سطر وحيد صار سطرين)."""
    if wrap != 40 or joined or not isinstance(src, str) or "<wordwrap>" in src.lower():  # 40: التلقائي. ما اختاره اللاعب يبقى
        return wrap
    wide = max((len(TOKEN_RE.sub("", x).strip()) for x in re.split(r"\r?\n|<br>", src)), default=0)
    return min(70, int(wide * 1.25)) if 35 <= wide <= 64 else wrap   # أطول من ذلك: إضافة تلفّه بنفسها


# محاذاة السطر وحده (MessageAlignmentEC وYanfly): سطر لُفّ إلى اثنين يحتاجها في الثاني أيضاً، وإلا قفز إلى اليسار وحده
_LINE_ALIGN = re.compile(r"\s*(?:(?:\\[A-Za-z]{2,8}(?![A-Za-z\[])|\\[A-Za-z]{1,8}\[[^\]\n]*\]|\\[{}])\s*)*?(\\(?:a[clr]|p[cr]|center)(?![A-Za-z\[])|\\(?:ta|align)\[[^\]\n]*\]|<(center|right)>)", re.I)


def arabize(text, mode="reshape_reverse", wrap=0, strip_harakat=False):
    """يجهّز النص العربي ليظهر صحيحاً داخل اللعبة."""
    if not text or mode == "none" or not has_arabic(text):
        return text
    # \n الحرفية فاصل أسطر في بعض الألعاب، لكنها في RPG Maker رمز (\n<الاسم> و\nl<الاسم> صندوق الاسم، \n[1] اسم الممثل)
    lit_nl = _LIT_NL.search(text)
    sep_default = "\\n" if (lit_nl and "\n" not in text) else "\n"
    parts = re.split(r"(\r\n|\n|%s)" % _LIT_NL.pattern, text)
    out = []
    for idx, part in enumerate(parts):
        if idx % 2:
            out.append(part)
            continue
        lines = _wrap(part, wrap) if wrap and wrap > 0 else [part]
        side = _LINE_ALIGN.match(part) if len(lines) > 1 else None
        if side:
            lines = lines[:1] + [side.group(1) + ln for ln in lines[1:]]
            end = side.group(2) and re.search("</%s>" % side.group(2), lines[-1], re.I)
            if end:   # وسم يُغلق (<center>…</center>): زوج كامل لكل سطر
                lines = [ln + end.group(0) for ln in lines[:-1]] + lines[-1:]
        done = []
        for ln in lines:
            mw = DIALOG_WRAP_RE.match(ln)
            if mw and has_arabic(mw.group(2)):
                # صيغة حوار بعض الألعاب: [المتحدث]: [النص] — نعالج النص فقط ونبقي الإطار كما هو
                done.append(mw.group(1) + arabize(mw.group(2), mode, 0, strip_harakat) + mw.group(3))
                continue
            lead = ""
            if mode in ("reshape_reverse", "reshape_reverse_lro"):
                # رموز التنسيق في أول السطر (الخط، الحجم، المحاذاة) تبقى في أوله لتُطبَّق على النص بعدها
                while True:
                    m0 = TOKEN_RE.match(ln)
                    if not m0 or m0.start() != 0 or _SHOWN_TOKEN.match(m0.group(0)):
                        break
                    lead += m0.group(0)
                    ln = ln[m0.end():]
                    sp = len(ln) - len(ln.lstrip(" "))
                    lead, ln = lead + ln[:sp], ln[sp:]
            # التشكيل لكل جزء بين الوسوم
            pos, buf = 0, []
            for m in TOKEN_RE.finditer(ln):
                buf.append(reshape(ln[pos:m.start()], strip_harakat))
                buf.append(m.group(0))
                pos = m.end()
            buf.append(reshape(ln[pos:], strip_harakat))
            shaped = "".join(buf)
            if mode in ("reshape_reverse", "reshape_reverse_lro"):
                v = _visual_colored(shaped, lead) if COLOR_RE.search(shaped) else _visual_line(shaped)
                if mode == "reshape_reverse_lro" and has_arabic(v):
                    # يمنع المتصفح من إعادة عكس النص (RPG Maker يرسم عبر Chromium)
                    v = LRO + TOKEN_RE.sub(lambda m: m.group(0) + LRO, v)
                done.append(lead + v)
            else:
                done.append(shaped)
        out.append(sep_default.join(done))
    return "".join(out)


# =====================================================================
# 4) فلترة النصوص القابلة للترجمة
# =====================================================================
def looks_translatable(s):
    if not isinstance(s, str):
        return False
    t = s.strip()
    if len(t) < 1 or not any(c.isalpha() for c in t):
        return False
    if has_arabic(t) or is_button_token(t):
        return False
    letters = [c.lower() for c in t if c.isalpha()]
    if len(letters) >= 8 and len(set(letters)) == 1:  # نص المصمم لقياس العرض (WWWWWWWWWWWW): ليس كلاماً
        return False
    if re.match(r"^(https?://|www\.)", t) or re.match(r"^#[0-9a-fA-F]{3,8}$", t) or re.match(r"^[0-9a-fA-F]{6,8}$", t):
        return False
    if " " not in t:
        if re.search(r"[\\/]", t) or re.search(r"\.(png|jpe?g|ogg|wav|mp3|m4a|webm|mp4|json|txt|ttf|otf|asset|prefab|tres|tscn|rpy|js|css)$", t, re.I):
            return False
        if "_" in t or re.match(r"^[a-z]+[A-Z]\w*$", t):  # some_id / camelCase
            return False
        if re.search(r"\.[A-Za-z0-9]{1,6}$", t) and not t.endswith(".."):  # اسم ملف: x.moc3 / a.b
            return False
        if re.search(r"\d", t) and re.search(r"[A-Za-z]", t) and not re.search(r"[a-z]{3}", t):  # رموز مثل A12
            return False
    if not TOKEN_RE.sub("", t).strip():
        return False
    return True


