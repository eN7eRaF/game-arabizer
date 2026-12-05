# @arabizer-part indent=0
class RenPyHandler(Handler):
    name = "Ren'Py"

    def _scan(self, path):
        txt, bom = _read_text(path)
        lines = txt.splitlines()
        tl_mode = any(re.match(r"^translate\s+\w+\s+\w+\s*:", l) for l in lines)
        items = []  # (line_idx, source)
        last_comment = last_old = None
        for i, line in enumerate(lines):
            s = line.strip()
            if tl_mode:
                if s.startswith("# ") and '"' in s:
                    m = RENPY_LINE.match("    " + s[2:])
                    last_comment = m.group(3) if m else None
                    continue
                if s.startswith("old "):
                    m = re.match(r'old\s+"((?:[^"\\]|\\.)*)"', s)
                    last_old = m.group(1) if m else None
                    continue
                if s.startswith("new ") and last_old is not None:
                    items.append((i, last_old))
                    last_old = None
                    continue
                m = RENPY_LINE.match(line)
                if m and last_comment is not None and not s.startswith("#"):
                    items.append((i, last_comment))
                    last_comment = None
            else:
                if s.startswith("#") or '"""' in s:
                    continue
                m = RENPY_LINE.match(line)
                if not m:
                    continue
                words = m.group(2).split()
                if words and words[0] in RENPY_SKIP:
                    continue
                if looks_translatable(m.group(3)) or (m.group(3).strip() and " " in m.group(3)):
                    items.append((i, m.group(3)))
        return lines, items, bom, txt

    def extract(self, path):
        _, items, _, _ = self._scan(path)
        return [(str(i), s) for i, s in items if s.strip()]

    def write(self, path, out_path, tr):
        lines, items, bom, txt = self._scan(path)
        for i, _ in items:
            if str(i) not in tr:
                continue
            new = re.sub(r'(?<!\\)"', '\\"', tr[str(i)].replace("\n", "\\n"))
            line = lines[i]
            if line.strip().startswith("new "):
                lines[i] = re.sub(r'"((?:[^"\\]|\\.)*)"', lambda _m: '"' + new + '"', line, count=1)
            else:
                m = RENPY_LINE.match(line)
                lines[i] = m.group(1) + m.group(2) + '"' + new + '"' + m.group(4)
        nl = "\r\n" if "\r\n" in txt else "\n"
        _write_text(out_path, nl.join(lines) + nl, bom)


# ---------- QSP (Quest Soft Player) ----------
_QSP_SHIFT = 5
_QSP_OUT = re.compile(r"^(\*?pl|\*?p|\*?nl|msg|act|\$?input)\b", re.I)


def _qsp_decode(s):
    return "".join(chr((ord(c) + _QSP_SHIFT) & 0xFFFF) if ord(c) != (0x10000 - _QSP_SHIFT) else chr(_QSP_SHIFT) for c in s)


def _qsp_encode(s):
    return "".join(chr((0x10000 - _QSP_SHIFT)) if ord(c) == _QSP_SHIFT else chr((ord(c) - _QSP_SHIFT) & 0xFFFF) for c in s)


def qsp_read(path):
    """يقرأ ملف لعبة QSP (الصيغة الجديدة). يعيد dict فيه المواقع بنصوصها المفكوكة."""
    raw = open(path, "rb").read()
    ucs = len(raw) >= 2 and raw[1] == 0
    text = raw.decode("utf-16-le", "surrogatepass") if ucs else raw.decode("cp1251", "replace")
    lines = text.split("\r\n")
    if lines[0] != "QSPGAME":
        raise ValueError("صيغة QSP القديمة غير مدعومة (احفظ اللعبة بمحرر QSP حديث)")
    g = {"ucs": ucs, "version": lines[1], "password": lines[2], "locs": [], "tail": []}
    n = int(_qsp_decode(lines[3]))
    i = 4
    for _ in range(n):
        loc = {"name": _qsp_decode(lines[i]), "desc": _qsp_decode(lines[i + 1]), "code": _qsp_decode(lines[i + 2]),
               "acts": []}
        na = int(_qsp_decode(lines[i + 3]))
        i += 4
        for _ in range(na):
            loc["acts"].append({"image": _qsp_decode(lines[i]), "name": _qsp_decode(lines[i + 1]),
                                "code": _qsp_decode(lines[i + 2])})
            i += 3
        g["locs"].append(loc)
    g["tail"] = lines[i:]
    return g


def qsp_write(g, path):
    out = ["QSPGAME", g["version"], g["password"], _qsp_encode(str(len(g["locs"])))]
    for loc in g["locs"]:
        out += [_qsp_encode(loc["name"]), _qsp_encode(loc["desc"]), _qsp_encode(loc["code"]),
                _qsp_encode(str(len(loc["acts"])))]
        for a in loc["acts"]:
            out += [_qsp_encode(a["image"]), _qsp_encode(a["name"]), _qsp_encode(a["code"])]
    text = "\r\n".join(out + g["tail"])
    data = text.encode("utf-16-le", "surrogatepass") if g["ucs"] else text.encode("cp1251", "replace")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    open(path, "wb").write(data)


_QSP57_BOOL_FN = re.compile(r"(?i)(?<![\w$#%])(strcomp|isnum|isplay)\s*\(")


def qsp57_compat_code(code):
    """ألعاب QSP 5.7 (Quest Navigator) تعتبر «الصح» = -1، والمحرك الحالي (5.8) يعيده 1.
    نجعل دوال الصح/الخطأ تعيد -1 كما في 5.7 (بإشارة سالب أمامها)، خارج النصوص فقط."""
    if not code or not _QSP57_BOOL_FN.search(code):
        return code
    lits, i, n = [], 0, len(code)
    while i < n:  # كل النصوص بين علامات التنصيص (العلامة المكررة داخلها تعني علامة حرفية)
        c = code[i]
        if c in "'\"":
            j = i + 1
            while j < n:
                if code[j] == c:
                    if j + 1 < n and code[j + 1] == c:
                        j += 2
                        continue
                    break
                j += 1
            lits.append((i, min(j + 1, n)))
            i = j + 1
        elif c == "!" and (i + 1 < n and code[i + 1] == "!"):  # تعليق حتى نهاية السطر
            e = code.find("\n", i)
            i = n if e < 0 else e
        else:
            i += 1
    out, last = [], 0

    def fix(seg):
        def rep(m):
            before = seg[:m.start()].rstrip()
            if before.endswith("-"):
                return m.group(0)  # عليها سالب أصلاً
            return "-" + m.group(0)
        return _QSP57_BOOL_FN.sub(rep, seg)
    for a, b in lits:
        out.append(fix(code[last:a]))
        out.append(code[a:b])
        last = b
    out.append(fix(code[last:]))
    return "".join(out)


_QSP_COMPOUND = re.compile(r"(\$[A-Za-z_\u0400-\u04FF][\w\u0400-\u04FF.]*(?:\[[^\]\r\n]*\])?)\s*([-*/])=(?!=)")


def qsp57_compound_code(code):
    """في المحرك الحالي (5.8) «‎$x -= 10» و«*=» و«/=» على متغير نصي يحوّل قيمته لسالب أو صفر
    (مثلاً طاقة الشخصية 180 تصير ‎-10 فتبقى «متعبة» دائماً)، بينما ‎5.7 كان يحسبها رقماً.
    نكتبها بالصيغة الطويلة التي تعمل في الاثنين: ‎$x = $x - (10)"""
    if not code or not re.search(r"[-*/]=", code):
        return code
    n = len(code)
    in_str = bytearray(n)
    i = 0
    while i < n:
        c = code[i]
        if c in "'\"":
            j = i + 1
            while j < n:
                if code[j] == c:
                    if j + 1 < n and code[j + 1] == c:
                        j += 2
                        continue
                    break
                j += 1
            for k in range(i, min(j + 1, n)):
                in_str[k] = 1
            i = j + 1
        elif c == "!" and i + 1 < n and code[i + 1] == "!":
            e = code.find("\n", i)
            e = n if e < 0 else e
            for k in range(i, e):
                in_str[k] = 1
            i = e
        else:
            i += 1
    edits = []
    for m in _QSP_COMPOUND.finditer(code):
        if in_str[m.start()] or in_str[m.end() - 1]:
            continue
        j, depth = m.end(), 0  # نهاية التعبير: «&» أو نهاية السطر خارج الأقواس والنصوص
        while j < n:
            ch = code[j]
            if not in_str[j]:
                if ch in "([":
                    depth += 1
                elif ch in ")]":
                    if depth == 0:
                        break
                    depth -= 1
                elif ch in "&\r\n" and depth == 0:
                    break
            j += 1
        expr = code[m.end():j].strip()
        if not expr:
            continue
        var, op = m.group(1), m.group(2)
        tail = code[m.end():j]
        trail = tail[len(tail.rstrip()):]
        edits.append((m.start(), j, "%s = %s %s (%s)%s" % (var, var, op, expr, trail)))
    for a, b, t in reversed(edits):
        code = code[:a] + t + code[b:]
    return code


QSP57_COMPAT_VER = "3"


_QSP_BUILTIN = {"args", "result", "usercom", "counter", "ongload", "ongsave", "onnewloc", "onactsel", "onobjsel",
                "onobjadd", "onobjdel", "curloc", "maintxt", "stattxt", "nosave", "disablescroll", "disablesubex",
                "debug", "fsize", "fname", "bcolor", "fcolor", "lcolor", "backimage", "usehtml", "selobj", "selact",
                "qspver", "user_text", "curacts", "lastobj", "rand", "rnd", "func", "input", "iif", "mid", "len", "instr",
                "replace", "str", "val", "trim", "ucase", "lcase", "max", "min", "arrsize", "arrpos", "arrcomp",
                "countobj", "getobj", "isnum", "isplay", "msecscount", "strcomp", "strfind", "strpos", "desc"}
_QSP_NAME = r"[^\W\d][\w.#]*"


def qsp57_split_vars(g):
    """في QSP 5.7 المتغير الرقمي (day) والنصي ($day) منفصلان، وفي 5.8 هما متغير واحد: تعيين $day يمسح day.
    (مثلاً اليوم يبقى «الاثنين» للأبد). نعيد تسمية النسخة النصية للأسماء المتعارضة فيعودان منفصلين."""
    codes = []
    for loc in g["locs"]:
        codes.append(loc["code"])
        codes += [a["code"] for a in loc["acts"]]
    allc = "\n".join(codes)
    # متغيرات بسيطة فقط (ليست مصفوفات): المصفوفات تحمل حالة اللعبة كلها وتغيير اسمها يضيّع الحفظات القديمة
    strs, arrs = set(), set()
    for m in re.finditer(r"\$(" + _QSP_NAME + r")(?![\w\u0400-\u04ff.#<])(\s*\[)?", allc):
        (arrs if m.group(2) else strs).add(m.group(1).lower())
    strs -= arrs
    # الاستخدام الرقمي يُبحث عنه في الكود خارج النصوص (حتى لا يُحسب class="..." في HTML)
    blank = []
    for c in codes:
        out, last = [], 0
        for a, b, _, _, _ in _qsp_literals(c):
            out.append(c[last:a])
            out.append("''")
            last = b
        out.append(c[last:])
        blank.append("".join(out))
    nums = set()
    for m in re.finditer(r"(?<![\w$.#\u0400-\u04ff'\"])(" + _QSP_NAME + r")\s*(?:[-+*/]?=|[<>!])", "\n".join(blank)):
        nm = m.group(1).lower()
        if nm in strs:
            nums.add(nm)
    bad = {"if", "elseif", "else", "and", "or", "no", "mod", "set", "let", "local", "end", "act", "loop", "while",
           "step", "to", "for"}
    conf = sorted(nums - _QSP_BUILTIN - bad, key=len, reverse=True)
    if not conf:
        return 0
    rx = re.compile(r"\$(" + "|".join(re.escape(c) for c in conf) + r")(?![\w\u0400-\u04ff.#])", re.I)
    sub = lambda t: rx.sub(lambda m: "$" + m.group(1) + "__s", t) if t else t  # noqa: E731
    for loc in g["locs"]:
        loc["code"] = sub(loc["code"])
        loc["desc"] = sub(loc["desc"])
        for a in loc["acts"]:
            a["code"] = sub(a["code"])
            a["name"] = sub(a["name"])
    return len(conf)


def qsp57_compat_file(src, dst):
    """نسخة من ملف اللعبة بقواعد 5.7 لمشغّل Quest Navigator (تُحدّث إذا تغيّر الأصل، مثلاً بعد التعريب)."""
    try:
        if os.path.isfile(dst) and os.path.getmtime(dst) >= os.path.getmtime(src) and \
                open(dst + ".ver").read().strip() == QSP57_COMPAT_VER:
            return dst
    except OSError:
        pass
    g = qsp_read(src)
    qsp57_split_vars(g)
    n = 0
    for loc in g["locs"]:
        loc["desc"] = qsp57_compound_code(loc["desc"])
        c = qsp57_compat_code(qsp57_compound_code(loc["code"]))
        n += c != loc["code"]
        loc["code"] = c
        for a in loc["acts"]:
            c = qsp57_compat_code(qsp57_compound_code(a["code"]))
            n += c != a["code"]
            a["code"] = c
    qsp_write(g, dst + ".tmp")
    os.replace(dst + ".tmp", dst)
    try:
        open(dst + ".ver", "w").write(QSP57_COMPAT_VER)
    except OSError:
        pass
    return dst


_QSP_ASSIGN = re.compile(r"^\$[^\W\d][\w.]*(?:\[[^\]]*\])?\s*=$", re.I)


def _qsp_prose(t):
    """نص موجه للاعب (جملة) وليس قيمة برمجية: ثلاث كلمات فأكثر، أو فيه وسوم عرض HTML."""
    plain = re.sub(r"<[^>]*>", " ", t)  # الوسوم ومسارات الصور ليست كلاماً
    words = [w for w in plain.split() if re.fullmatch(r"[\-–—«\"'(]*[^\W\d_]{2,}[.,!?…:;\"'»)\-]*", w)]
    return len(words) >= 3


def _qsp_literals(code):
    """يحلل كود QSP ويعيد النصوص بين علامات التنصيص: (بداية، نهاية، علامة، المحتوى، هل تُعرض للاعب)."""
    res, i, n = [], 0, len(code)
    stmt_start, depth = 0, 0
    while i < n:
        c = code[i]
        if c in "'\"":
            q, j, buf = c, i + 1, []
            while j < n:
                if code[j] == q:
                    if j + 1 < n and code[j + 1] == q:
                        buf.append(q)
                        j += 2
                        continue
                    break
                buf.append(code[j])
                j += 1
            prefix = code[stmt_start:i]
            pl = prefix.strip()
            low = pl.lower()
            # إزالة شروط if/elseif/else في السطر الواحد: «if x: '...' else: '...'» — ما بعد آخر شرط هو المهم.
            # النصوص السابقة في السطر نُفرغها أولاً حتى لا تُحسب كلماتها أو نقطتاها (مثل «exec:gt»)
            if re.search(r"\b(if|elseif|else)\b", low):
                noq = re.sub(r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"", "''", low)
                cut = None
                for mm in re.finditer(r"(?:^|[\s&:'])(?:if|elseif)\b[^:]*:|(?:^|[\s'])else\b\s*:?", noq):
                    cut = mm.end()
                if cut is not None:
                    low = noq[cut:].strip()
            display = False
            if depth == 0:
                if low == "":
                    display = True  # سطر فيه نص فقط = طباعة
                else:
                    m = _QSP_OUT.match(low)
                    if m:
                        kw = m.group(1)
                        tail = low[m.end():].strip()
                        if kw == "act":
                            display = tail == ""  # النص الأول فقط بعد act هو اسم الفعل
                        elif not tail.endswith((",", "(")) and "=" not in tail:
                            display = True
                    elif _QSP_ASSIGN.match(low) and _qsp_prose("".join(buf)):
                        # نص كامل يُخزَّن في متغير ثم يُعرض لاحقاً (مثل نكت مخزنة في مصفوفة: ‎$joke[10] = '...')
                        # إن كان نفس النص يُقارن في مكان آخر يبقى محجوزاً ولا يُترجم (_qsp_reserved)
                        display = True
                    elif _QSP_ASSIGN.match(low) and q == "'":
                        # قيمة قصيرة في متغير ($day = 'Понедельник'): تُترجم فقط إن كان المتغير يُعرض للاعب (_qsp_shown_vars)
                        display = None
            res.append((i, j + 1, q, "".join(buf), display))
            i = j + 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth = max(0, depth - 1)
        elif c in "\r\n&" and depth == 0:
            stmt_start = i + 1
        elif c == ":" and depth == 0 and re.match(r"^\s*act\b", code[stmt_start:i], re.I):
            stmt_start = i + 1
        elif c == "!" and depth == 0 and code[stmt_start:i].strip() == "":
            # تعليق فقط في بداية الأمر؛ أما «x ! -1» فهو عامل «لا يساوي»
            # تعليق حتى نهاية السطر — لكن النص بين علامات التنصيص أو الأقواس داخله يبقى جزءاً منه حتى لو امتد أسطراً
            # (!'<div ...>\n...\n</div>' تعليق متعدد الأسطر في QSP)
            while i < n and code[i] not in "\r\n":
                ch = code[i]
                if ch in "'\"":
                    j = i + 1
                    while j < n:
                        if code[j] == ch:
                            if j + 1 < n and code[j + 1] == ch:
                                j += 2
                                continue
                            break
                        j += 1
                    i = j + 1
                    continue
                if ch == "{":
                    d2, j = 1, i + 1
                    while j < n and d2:
                        d2 += {"{": 1, "}": -1}.get(code[j], 0)
                        j += 1
                    i = j
                    continue
                i += 1
            continue
        i += 1
    return res


def _qsp_reserved(g):
    """نصوص تُستخدم في منطق اللعبة (أسماء مواقع، مقارنات، أوامر) — لا نترجمها أبداً حتى لا تتعطل اللعبة."""
    r = {loc["name"] for loc in g["locs"]}
    for loc in g["locs"]:
        for code in [loc["code"]] + [a["code"] for a in loc["acts"]]:
            for _, _, _, val, disp in _qsp_literals(code):
                if disp is False:
                    r.add(val)
    return r


_QSP_VAR_BEFORE = re.compile(r"\$([\w\u0400-\u04ff.]+)\s*=\s*$")


def _qsp_shown_vars(g):
    """متغيرات نصية تُعرض للاعب كما هي (‎<<$day>>‎ داخل نص العرض) ولا تُستخدم كمفتاح أو اسم موقع أو ملف."""
    shown, bad = set(), set()
    for loc in g["locs"]:
        for code in [loc["code"]] + [a["code"] for a in loc["acts"]]:
            for mm in re.finditer(r"<<\s*\$([\w\u0400-\u04ff.]+)\s*>>", code):
                v = mm.group(1).lower()
                ctx = code[max(0, mm.start() - 60):mm.start()]
                line = ctx.rsplit("\n", 1)[-1].lower()
                if re.search(r"\[\s*'?$|src\s*=\s*\S*$|href\s*=\s*\S*$|\b(gt|gs|goto|xgt|xgoto|gosub|func|dynamic|"
                             r"arrpos|play|close|view|addobj|delobj)\b", line):
                    bad.add(v)
                else:
                    shown.add(v)
            for mm in re.finditer(r"\[\s*\$([\w\u0400-\u04ff.]+)\s*\]|\b(?:gt|gs|goto|xgt|xgoto|gosub|func|"
                                  r"arrpos|view|play)\b[^\r\n&]*?\$([\w\u0400-\u04ff.]+)", code, re.I):
                bad.add((mm.group(1) or mm.group(2)).lower())
    return shown - bad


_QSP_EXEC_MSG = re.compile(r"""\bmsg\s*(?:'((?:[^']|'')*)'|"((?:[^"]|"")*)")""", re.I)
_QSP_ASSIGN_BEFORE = re.compile(r"(?:^|[\r\n&:])\s*\$[\w\u0400-\u04ff.#]+(?:\[[^\]]*\])?\s*=\s*$")
_QSP_LABEL = re.compile(r"[^\W\d_][^\W_]*(?:#\d+)?(?: [^\W\d_][^\W_]*){0,2}")


def _qsp_label(v):
    """اسم أو عنوان قصير يبدأ بحرف كبير (Евгения، Неизвестно#5، Сергей Смирнов)."""
    return 3 <= len(v) <= 40 and v[:1].isupper() and bool(_QSP_LABEL.fullmatch(v))


def qnav_display_map(qsp_path):
    """خريطة العرض للمشغّل: نصوص كاملة (قيم محفوظة في المتغيرات وفي ملفات الحفظ القديمة) وأسماء تُستبدل
    عند العرض فقط، دون تغيير منطق اللعبة. تُبنى من ذاكرة الترجمة."""
    d = os.path.dirname(os.path.abspath(qsp_path))
    mem = None
    for _ in range(6):
        p = os.path.join(d, BACKUP_DIR, "memory.json")
        if os.path.isfile(p):
            mem = p
            break
        d = os.path.dirname(d)
    if not mem:
        return None
    try:
        m = json.load(open(mem, encoding="utf-8"))
        m = m.get("memory", m)
    except Exception:  # noqa
        return None
    exact, names, pat = {}, {}, []
    for k, v in m.items():
        if not isinstance(v, str) or not has_arabic(v) or len(k) > 600 or k.strip() != k or not k:
            continue
        if "<<" in k:
            # قالب فيه قيم متغيرة (msg 'Я нашел <<random>> рублей!'): يُطابق النص بعد التعويض
            bare = re.sub(r"<<.*?>>", "", k)
            if "<" not in bare and ">" not in bare and len(bare.strip()) >= 4 and len(k) <= 300 \
                    and all(t in v for t in re.findall(r"<<.*?>>", k)):
                pat.append([k, v])
            continue
        if "<" in k:
            continue
        exact[k] = v
        mm = re.fullmatch(r"(.{2,40}?) \(([^()<>]{1,50})\)", k)
        if _qsp_label(k) or (mm and _qsp_label(mm.group(1))):  # «Chu Chuannan (sister)»
            names[k] = v
    return {"exact": exact, "names": names, "pat": pat}


_QSP_MEDIA_EXT = re.compile(r"\.(?:png|jpe?g|gif|webp|bmp|mp4|webm|ogv|mp3|ogg|wav|m4a)\b", re.I)
_QSP_ASSIGN_VAR = re.compile(r"\$([^\W\d][\w.#Ѐ-ӿ一-鿿]*)(?:\[[^\]]*\])?\s*=\s*$")


def _qsp_path_vars(g):
    """متغيرات نصية تدخل في مسارات الصور/الأصوات (src="images\\npc\\<<$GS.name>>.png"):
    قيمها لا تُترجم في الكود (وإلا ينكسر المسار)، وتُترجم عند العرض فقط."""
    out = set()
    var_rx = re.compile(r"<<\s*\$?([^\W\d][\w.#Ѐ-ӿ一-鿿]*)\s*>>|\$([^\W\d][\w.#Ѐ-ӿ一-鿿]*)")
    for loc in g["locs"]:
        for txt in [loc["desc"], loc["code"]] + [a["code"] for a in loc["acts"]]:
            for line in txt.split("\n"):
                if not _QSP_MEDIA_EXT.search(line):
                    continue
                for m in _QSP_MEDIA_EXT.finditer(line):
                    seg = line[max(0, m.start() - 250):m.start()]
                    low = seg.lower()
                    cut = max(low.rfind("src="), low.rfind("images"), low.rfind("img "), low.rfind("view "),
                              low.rfind("play "))
                    if cut < 0:
                        cut = max(seg.rfind('"'), seg.rfind("'"))
                    for v in var_rx.finditer(seg[max(cut, 0):]):
                        out.add((v.group(1) or v.group(2)).lower())
    return out


def _qsp_short_ok(code, s, val, shown):
    """قيمة قصيرة مخزنة في متغير معروض: كلمات فقط (بدون رموز برمجية)."""
    m = _QSP_VAR_BEFORE.search(code[max(0, s - 120):s])
    if not m or m.group(1).lower() not in shown:
        return False
    return bool(re.fullmatch(r"[^\W\d_][^\W_]*(?:[ \-][^\W_]+){0,4}", val.strip())) and 3 <= len(val.strip()) <= 40


# ---------------- إصلاحات خاصة بألعاب معيّنة ----------------
# أخطاء في الألعاب الأصلية نفسها (أو تعريب واجهة مرسومة كصور). تُطبَّق تلقائياً في كل تعريب، فلا تضيع
# إن حُذفت اللعبة وأُعيد تنزيلها. اللعبة تُعرف بمحتواها (أسماء مواقع QSP) لا باسم مجلدها.
# ويمكن إضافة إصلاحات محلية بنفس الصيغة في ملفات JSON داخل مجلد البرنامج: game_fixes/*.json
_SOB_MENU_CSS = """/* معرّب الألعاب: أزرار قائمة البداية مرسومة كصور بالروسي — نخفي الصورة ونكتب العربي فوقها */
#img_start, #img_cont, #img_info, #img_history {
  background-image: none !important;
  overflow: visible !important;
}
#img_start > a, #img_cont > a, #img_info > a, #img_history > a {
  text-decoration: none;
}
#img_start > a::after, #img_cont > a::after, #img_info > a::after, #img_history > a::after {
  display: block;
  height: 60px;
  line-height: 60px;
  white-space: nowrap;
  direction: rtl;
  text-align: left;
  font-family: "Geeza Pro", "Al Nile", "Baghdad", "Noto Sans Arabic", "DejaVu Sans", sans-serif;
  font-weight: 900;
  font-size: 50px;
  letter-spacing: 0;
  color: #eef6ff;
  -webkit-text-stroke: 2px #2f7dff;
  text-shadow: 0 0 6px #4da3ff, 0 0 14px #1f6bff, 0 0 26px #1f6bff;
  transition: color .15s, text-shadow .15s, -webkit-text-stroke-color .15s;
}
#img_start > a::after   { content: "العب"; }
#img_cont > a::after    { content: "متابعة"; }
#img_info > a::after    { content: "معلومات"; }
#img_history > a::after { content: "التحديثات"; }
#img_start:hover > a::after, #img_cont:hover > a::after,
#img_info:hover > a::after, #img_history:hover > a::after {
  color: #ffffff;
  -webkit-text-stroke-color: #ff2a55;
  text-shadow: 0 0 6px #ff5577, 0 0 16px #ff1f4b, 0 0 30px #ff1f4b;
}
"""
GAME_FIXES = [
    {"id": "sob-muscovite-tank", "name": "Son of a Bitch — خزان الموسكفيتش (سيارة اليانصيب) سعته صفر",
     "locs": ["gs_gg_buy_car_var", "gas_station", "car", "tc"],
     "qsp_inject": [
         {"loc": "car", "code": "if $gg['Тачка'] = 6 and $taxi['бензин_бак'] <= 0: $taxi['бензин_бак'] = 50 & $taxi['шины'] = 470"},
         {"loc": "gas_station", "code": "if $gg['Тачка'] = 6 and $taxi['бензин_бак'] <= 0: $taxi['бензин_бак'] = 50 & $taxi['шины'] = 470"},
     ]},
    {"id": "sob-menu-css", "name": "Son of a Bitch — أزرار القائمة الرئيسية بالعربي",
     "locs": ["gs_gg_buy_car_var", "gas_station"], "qnav_css": _SOB_MENU_CSS},
]


def game_fix_list():
    out = list(GAME_FIXES)
    d = os.path.join(CACHE_DIR, "game_fixes")
    try:
        for n in sorted(os.listdir(d)):
            if n.endswith(".json"):
                try:
                    x = json.load(open(os.path.join(d, n), encoding="utf-8"))
                    out += x if isinstance(x, list) else [x]
                except Exception:  # noqa
                    pass
    except OSError:
        pass
    return out


def _root_of(path):
    """مجلد اللعبة (الذي فيه مجلد النسخ الاحتياطي) لملف داخلها."""
    d = os.path.dirname(os.path.abspath(path))
    for _ in range(8):
        if os.path.isdir(os.path.join(d, BACKUP_DIR)):
            return d
        nd = os.path.dirname(d)
        if nd == d:
            break
        d = nd
    return None


def qsp_apply_fixes(g, out_path, log=print):
    """يطبّق الإصلاحات المطابقة لهذه اللعبة على ملفها المعرّب (وملف تنسيق المشغّل إن وُجد)."""
    names = {loc["name"] for loc in g["locs"]}
    by = {loc["name"]: loc for loc in g["locs"]}
    applied = []
    for fx in game_fix_list():
        locs = fx.get("locs") or []
        if not locs or not all(n in names for n in locs):
            continue
        for inj in fx.get("qsp_inject") or []:
            loc = by.get(inj.get("loc"))
            code = (inj.get("code") or "").strip()
            if loc is None or not code or code in loc["code"]:
                continue
            loc["code"] = code + "\r\n" + loc["code"]
        if fx.get("qnav_css"):
            root = _root_of(out_path)
            if root:
                p = os.path.join(root, BACKUP_DIR, "qnav_overlay.css")
                try:
                    old = open(p, encoding="utf-8").read() if os.path.isfile(p) else None
                    if old != fx["qnav_css"]:
                        _write_text(p, fx["qnav_css"])
                except Exception as ex:  # noqa
                    log("إصلاح %s: %s" % (fx.get("id"), ex))
        applied.append(fx.get("name") or fx.get("id"))
    for a in applied:
        log("🔧 إصلاح خاص بهذه اللعبة: %s" % a)
    return applied


def _qsp_fix_quotes(orig, new):
    """المترجم يحوّل علامات التنصيص المزخرفة (“ ” ’ `) إلى " و ' العادية، وهذه تكسر الكود حين يُدرج النص
    داخل رابط أمر (href="exec:gt '...','<<$x.bio>>'") أو نص QSP. نحوّل ما أضافه المترجم إلى « » و ’
    في النص فقط (لا داخل الوسوم ولا <<...>>)."""
    parts = re.split(r"(<<.*?>>|<[^<>]+>)", orig)
    o_txt = "".join(parts[0::2])
    dq, sq = '"' not in o_txt, "'" not in o_txt
    if not (dq or sq) or ('"' not in new and "'" not in new):
        return new
    out, open_q = [], [True]

    def fix(t):
        if dq and '"' in t:
            buf = []
            for ch in t:
                if ch == '"':
                    buf.append("«" if open_q[0] else "»")
                    open_q[0] = not open_q[0]
                else:
                    buf.append(ch)
            t = "".join(buf)
        if sq:
            t = t.replace("'", "’")
        return t
    for i, p in enumerate(re.split(r"(<<.*?>>|<[^<>]+>)", new)):
        out.append(p if i % 2 else fix(p))
    return "".join(out)


class QspHandler(Handler):
    name = "QSP"

    def _items(self, g):
        reserved = _qsp_reserved(g)
        shown = _qsp_shown_vars(g)
        pvars = _qsp_path_vars(g)

        def ok(t):
            return t and t not in reserved and looks_translatable(TOKEN_QSP.sub("", t) or t)

        def pathval(code, s):
            m = _QSP_ASSIGN_VAR.search(code[max(0, s - 120):s])
            return bool(m and m.group(1).lower() in pvars)

        def lits(code, pre):
            for k, (s, _, _, val, disp) in enumerate(_qsp_literals(code)):
                if (disp or (disp is None and _qsp_short_ok(code, s, val, shown))) and ok(val) \
                        and not pathval(code, s):
                    yield pre + str(k), val
        # أسماء وعناوين تُخزَّن في متغيرات وتُستخدم في منطق اللعبة أيضاً ($characters[] = 'Евгения'):
        # لا نغيّرها في الكود، بل نترجمها لتُستبدل عند العرض فقط (qnav: _arabizer_qnav/dmap.js)
        locnames = {loc["name"] for loc in g["locs"]}
        seen = set()
        for li, loc in enumerate(g["locs"]):
            for code in [loc["code"]] + [a["code"] for a in loc["acts"]]:
                for k, (s, _, _, val, disp) in enumerate(_qsp_literals(code)):
                    if val not in seen and val not in locnames and (
                            (disp is not True and _qsp_label(val) and _QSP_ASSIGN_BEFORE.search(code[max(0, s - 120):s]))
                            or (pathval(code, s) and ok(val))):
                        seen.add(val)
                        yield "X:%d:%d" % (li, k), val
                    # رسائل داخل روابط الأوامر (‎<a href="exec:msg'...'">‎): الرابط لا يُغيَّر، والرسالة تُترجم عند ظهورها
                    if "msg" in val.lower():
                        for j, mm in enumerate(_QSP_EXEC_MSG.finditer(val)):
                            t = (mm.group(1) if mm.group(1) is not None else mm.group(2) or "")
                            t = t.replace("''", "'").replace('""', '"').strip()
                            if t and t not in seen and looks_translatable(TOKEN_QSP.sub("", t) or t):
                                seen.add(t)
                                yield "X:%d:%d:m%d" % (li, k, j), t
        for li, loc in enumerate(g["locs"]):
            if ok(loc["desc"]):
                yield "L%d:d" % li, loc["desc"]
            yield from lits(loc["code"], "L%d:c:" % li)
            for ai, act in enumerate(loc["acts"]):
                if ok(act["name"]):
                    yield "L%d:a%d:n" % (li, ai), act["name"]
                yield from lits(act["code"], "L%d:a%d:c:" % (li, ai))

    def extract(self, path):
        return list(self._items(qsp_read(path)))

    def write(self, path, out_path, tr):
        g = qsp_read(path)

        def patch(code, prefix):
            lits = _qsp_literals(code)
            for k in range(len(lits) - 1, -1, -1):
                key = prefix + str(k)
                if key in tr:
                    s, e, q, val, _ = lits[k]
                    code = code[:s] + q + _qsp_fix_quotes(val, tr[key]).replace(q, q + q) + q + code[e:]
            return code
        for li, loc in enumerate(g["locs"]):
            if "L%d:d" % li in tr:
                loc["desc"] = _qsp_fix_quotes(loc["desc"], tr["L%d:d" % li])
            loc["code"] = patch(loc["code"], "L%d:c:" % li)
            for ai, act in enumerate(loc["acts"]):
                if "L%d:a%d:n" % (li, ai) in tr:
                    act["name"] = _qsp_fix_quotes(act["name"], tr["L%d:a%d:n" % (li, ai)])
                act["code"] = patch(act["code"], "L%d:a%d:c:" % (li, ai))
        try:
            qsp_apply_fixes(g, out_path)
        except Exception as ex:  # noqa
            print("game fixes:", ex)
        qsp_write(g, out_path)


TOKEN_QSP = re.compile(r"<<.*?>>|<[^<>]+>")


SUPPORTED_EXT = {".json", ".csv", ".tsv", ".po", ".pot", ".txt", ".ini", ".properties", ".cfg",
                 ".lang", ".xml", ".resx", ".rpy", ".qsp", ".gam", ".ks", ".rxdata", ".rvdata", ".rvdata2"}


