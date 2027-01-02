# @arabizer-part indent=0
# ================= WOLF RPG Editor 2.x: الترجمة أثناء اللعب =================
# wolf-plugin/ (winmm.dll بجانب اللعبة) يرسل كل جملة تُرسم ومقاسها إلى ‎POST /wolf‎، ونرد بها عربية جاهزة للرسم: حروف
# محجوزة (S4_MAP) بترتيب العرض، ملفوفة داخل مربعها. اللعبة لا ترى العربي في منطقها ولا في حفظها.
WOLF_LIVE_INI = "arabizer_live.ini"
WOLF_LIVE_DAT = "arabizer_live.dat"      # ما تقرؤه الإضافة عند البدء: يظهر بلا البرنامج
WOLF_LIVE_BOXES = "arabizer_live.boxes"  # سطر لكل جملة: [الأصل بالست عشري، العرض، حجم الخط، س، ص، الأسطر، المحاذاة، ارتفاع خطنا، أكواد بدايته]
WOLF_LIVE_RUN = "arabizer_live.run"      # حارس الأعطال داخل الإضافة: كم مرة توقفت اللعبة قبل أن تكمل دقيقة
WOLF_LIVE_FONT = "arabizer_live.ttf"
WOLF_LIVE_FACE = "Arabizer Live"         # غير اسم خط تعريب الملفات: خطان باسم واحد يختار Windows بينهما كما يشاء
WOLF_LIVE_FILES = ("winmm.dll", WOLF_LIVE_INI, WOLF_LIVE_FONT, WOLF_LIVE_DAT, WOLF_LIVE_BOXES, WOLF_LIVE_RUN, "arabizer_live.log")
WOLF_LIVE_URL = "https://raw.githubusercontent.com/eN7eRaF/game-arabizer/main/wolf-plugin/build/winmm.dll"
WOLF_LIVE_MAGIC = b"ARWL2"

# الأكواد بعد تجهيز المحرك: 1، ثم طول ما بعده (ومعه بايت الطول)، ثم نوعه وقيمه. العدد رقمان أو ثلاثة بأساس 64، كل رقم ومعه
# 14، ثم 1. قُرئت من محرك 2.24 وهو يجهّز كل كود: 2 اللون، 3 حجم الخط، 9 ‎\r‎، 0x13 إلى 0x15 المحاذاة، 0x18 و0x19 تحريك،
# 0x1d و0x1e مكان
_WL_ALIGN = (b"\x01\x02\x15", b"\x01\x02\x14", b"\x01\x02\x15")     # ‎<R>‎ لليسار واليمين، و‎<C>‎ للوسط
_WL_PLACE = re.compile(rb"(\x01\x05[\x18\x19\x1d\x1e]...)", re.S)            # «ابدأ الرسم من هنا»: ما بعده جملة مستقلة
_WL_HEAD = re.compile(rb"(?:\x01\x06\x02.{4}|\x01\x05\x03.{3}|\x01\x04\x11..)*", re.S)
_WL_TAIL = re.compile(rb"(?:\x01\x06\x02.{4}|\x01\x05\x03.{3}|\x01\x04\x11..|[\n ])*\Z", re.S)
_WL_STYLE = (17, 3, 2)                                                # الخط ثم الحجم ثم اللون
_WL_RUBY = re.compile(rb"\x01\x02\x09([^,\]\n]*),[^\]\n]*\]")       # ‎\r[كلمة,قراءتها]‎: القراءة لا تُترجم
_WL_SIDE = re.compile(rb"\x01\x02([\x13-\x15])")
_WL_COLOR0 = b"\x01\x06\x02\x0e\x0e\x0e\x01"                          # لون الكتابة المعتاد ‎\c[0]‎
_WL_CODE = re.compile(r"\\[cv]\[(\d+)\]")


def _wl_codes(b):
    """(مكانه، الكود) لكل كود في النص."""
    i = 0
    while i < len(b):
        if b[i] == 1 and i + 1 < len(b) and b[i + 1]:
            yield i, b[i:i + 1 + b[i + 1]]
            i += 1 + b[i + 1]
        else:
            i += 2 if (0x81 <= b[i] <= 0x9f or 0xe0 <= b[i] <= 0xfc) else 1


def _wl_style(codes, style):
    """يجدّد الهيئة ‎{نوع الكود: الكود}‎ بما مرّ من لون وحجم وخط."""
    for c in codes:
        if c[2:3] and c[2] in _WL_STYLE:
            style[c[2]] = c
    return style


def _wl_decode(b, style=None, size=0):
    """(النص، أكواده). كل تغيير لون أو حجم أو خط يصير ‎\\c[رقم]‎ فيه الهيئة كلها، فتبقى على كلمتها بعد عكس السطر. وغيره ‎\\v[رقم]‎.
    المترجم يحمي الاثنين. والأول (‎\\c[0]‎) هو الهيئة قبل النص."""
    b = _WL_RUBY.sub(rb"\1", b)
    found = list(_wl_codes(b))
    used = [t for t in _WL_STYLE if any(c[2:3] and c[2] == t for _i, c in found)]
    first = {2: _WL_COLOR0, 3: _wl_size(size or 20), 17: b"\x01\x04\x11\x0e\x01"}
    now = {t: (style or {}).get(t, first[t]) for t in used}
    codes, text, at, last = [b"".join(now.values())], "", 0, -1
    for i, c in found:
        text += b[at:i].decode("cp932", "replace")
        at = i + len(c)
        kind = "v"
        if c[2:3] and c[2] in now:
            now[c[2]], kind = c, "c"
            c = b"".join(now[t] for t in used)
            if last == i and text.endswith("\\c[%d]" % (len(codes) - 1)):  # لون وخط معاً: هيئة واحدة
                codes[-1], last = c, at
                continue
        codes.append(c)
        text += "\\%s[%d]" % (kind, len(codes) - 1)
        last = at
    return text + b[at:].decode("cp932", "replace"), codes


def _wl_visual(row):
    """ترتيب العرض. «[Esc]» في WOLF نص يراه اللاعب، لا رمز كما في محركات أخرى."""
    row = "".join(t if i % 2 else t.replace("[", "\uE000").replace("]", "\uE001") for i, t in enumerate(re.split(r"(\\[cv]\[\d+\])", row)))
    return arabize(row, "reshape_reverse", 0).replace("\uE000", "[").replace("\uE001", "]")


def _wl_encode(text, codes):
    out, at = b"", 0
    for m in _WL_CODE.finditer(text):
        out += s4_encode(text[at:m.start()]) + (codes[int(m[1])] if int(m[1]) < len(codes) else b"")
        at = m.end()
    return out + s4_encode(text[at:])


_WL_FONTS = {}
_WL_LOCK = threading.Lock()  # ملفا المحفوظ: اللعبة تضيف وهي مفتوحة، والحفظ من «مراجعة الترجمة» يعيد كتابتهما


def _wl_advances(path):
    """{الحرف: عرضه} من ارتفاع الخط كله، أو None بلا خط."""
    try:
        key = (path, os.path.getmtime(path))
        if key not in _WL_FONTS:
            from fontTools.ttLib import TTFont
            f = TTFont(path)
            per = float(f["OS/2"].usWinAscent + f["OS/2"].usWinDescent) or 1.0
            _WL_FONTS[key] = {chr(c): f["hmtx"][g][0] / per for c, g in f.getBestCmap().items()}
        return _WL_FONTS[key]
    except Exception:  # noqa
        return None


def _wl_wrap(line, limit, width):
    """يلف سطراً واحداً بعرضه الحقيقي."""
    out, cur = [], ""
    for w in line.split(" "):
        cand = cur + " " + w if cur else w
        if cur and width(cand) > limit:
            out.append(cur)
            cur = w
        else:
            cur = cand
    return out + [cur]


def _wl_carry(rows):
    """اللون المفتوح في آخر سطر يبدأ به ما بعده: كل سطر يُعكس وحده."""
    out, color = [], ""
    for r in rows:
        out.append(color + r)
        cs = COLOR_RE.findall(r)
        color = "\\c[%s]" % cs[-1] if cs else color
    return out


def _wl_joins(rows, plain):
    """الأسطر بعد وصل ما قُسم لضيق المربع وحده، ومعها النص في سطر واحد إن كان كلاماً لا قائمة.

    plain: أسطر الأصل. فاصل بقي بعده مكان للكلمة التالية وضعه كاتب اللعبة، فلا يُوصل: قائمة أزرار، أو عناوين. ونهاية جملة، أو اسم
    في أول سطر، يُوصلان إن ضاق المربع ولم يكن فيه غيرهما."""
    whole = [" ".join(r.strip() for r in rows)]
    if len(rows) != len(plain) or len(rows) < 2:
        return [whole]
    most, out, speech = max(map(len, plain)), [rows[0]], True
    for i in range(1, len(rows)):
        up, word = plain[i - 1].rstrip(), (plain[i].split() or [""])[0]
        full, end = bool(word and up) and len(up) + 1 + len(word) > most, up[-1:] in tuple(".!?…\"'")
        if full and not end and word[0].isalpha() and word[0] == word[0].lower():
            out[-1] = out[-1].rstrip() + " " + rows[i].strip()
        else:
            out.append(rows[i])
            speech = speech and (end or full)
    return [out] + ([whole] if speech else [])


def wolf_live_fit(ar, limit, lines, width, plain=()):
    """(الأسطر، تصغير الخط) بحيث لا يخرج النص عن عرض limit ولا يزيد على lines سطراً. الأفضل: كما هو، ثم اللف، ثم خط أصغر."""
    rows = ar.split("\n")
    lines = max(lines, len(rows))
    got = (rows, 1.0)
    for k in (1.0, 0.9, 0.8, 0.7):
        for src in [rows] + _wl_joins(rows, plain):
            got = ([x for r in src for x in _wl_wrap(r, limit / k, width)], k)
            if len(got[0]) <= lines and all(width(x) * k <= limit for x in got[0]):
                return got
    return got


def _wl_size(px):
    return bytes((1, 5, 3, 14 + px // 64, 14 + px % 64, 1))


class WolfLive:
    """رد البرنامج على الإضافة، وما يحفظه بجانب كل لعبة."""

    def __init__(self, live):
        self.live = live
        self.roots, self.places, self.casts, self.cast_lock, self.texts = {}, {}, {}, threading.Lock(), {}

    def root(self, gid):
        if gid and gid not in self.roots:
            for e in lib_load():
                if e.get("engine") == "wolf":
                    for r in wolf_live_roots(e.get("path") or ""):
                        self.roots[wolf_live_id(r)] = r
        return self.roots.get(gid)

    def places_of(self, root):
        """{مكان النص: [أعرض ما رُسم فيه، أكثر أسطره]}: مربع الحوار يُعرف مما مرّ فيه."""
        if root not in self.places:
            self.places[root] = {}
            for row in _wl_boxes(root):
                self.learn(root, row[1:8])
        return self.places[root]

    def learn(self, root, box):
        w, size, x, y, lines, _align, _cell = box
        p = self.places.setdefault(root, {}).setdefault((x, y, size), [0, 1])
        p[0], p[1] = max(p[0], w), max(p[1], lines)
        return p

    def asker(self, root, translate):
        """دالة الترجمة ومعها أسماء شخصيات هذه اللعبة. اسم لم يُعرف بعد: translate ينتظر الشبكة لأجله، وpeek لا ينتظر."""
        wait = translate == self.live.translate

        own = self.own(root) if root else {}

        def plain(t):
            return own.get(t) or translate(t, "none")

        def ask(t):
            got = _wl_named(t, self.cast(root), plain) if root else plain(t)
            if got is None and wait:
                got = _wl_named(t, self.cast(root, True), plain) or plain(t)
            return got
        return ask

    def own(self, root):
        """{النص: ترجمته} في هذه اللعبة نفسها: ما كتبه اللاعب، ثم ما عُرّب أو حُسّن فيها. قبل الذاكرة المشتركة بين الألعاب."""
        files = (_wl_memory(root), manual_path(root))
        sig = [os.path.getmtime(f) if os.path.isfile(f) else 0 for f in files]
        if self.texts.get(root, [None])[0] != sig:
            got = {s: t for s, t in tr_load(files[0]).items() if isinstance(t, str) and has_arabic(t)}
            self.texts[root] = sig, dict(got, **manual_load(root))
        return self.texts[root][1]

    def cast(self, root, ask=False):
        """أسماء اللعبة، تُقرأ مرة في كل تشغيل لها (rebuild ينساها). ask: يسأل المترجم عمّا لم يُعرف منها، مرة في الدقيقة."""
        with self.cast_lock:
            got, at = self.casts.get(root, (None, 0))
            if got is None or ask and time.time() - at > 60:
                got, at = wolf_cast(root, ask), time.time() if ask else at
                self.casts[root] = got, at
            return got

    def reply(self, body, root, box, ask, lead=b""):
        """(الجملة جاهزة للرسم، العرض الذي تُحاذى فيه أو 0)، أو (b"", 0) إن لم يكن فيها ما يُترجم."""
        w, size, _x, _y, lines, align, cell = box
        style = _wl_style([c for _i, c in _wl_codes(lead)], {})
        parts, out, changed, wide = _WL_PLACE.split(body), [], False, 0
        adv = _wl_advances(os.path.join(root, WOLF_LIVE_FONT)) if root and size > 0 else None
        if adv:
            self.places_of(root)
            limit, most = self.learn(root, box)
        for i, part in enumerate(parts):
            head = _WL_HEAD.match(part).group(0)
            core = part[len(head):]
            tail = _WL_TAIL.search(core).group(0)
            core = core[:len(core) - len(tail)]
            side = _WL_SIDE.search(core)
            if side:  # محاذاة داخل الجملة: للسطر كله
                align, core = side.group(1)[0] - 0x13, _WL_SIDE.sub(b"", core)
            _wl_style([c for _i, c in _wl_codes(head)], style)
            text, codes = _wl_decode(core, style, size)
            _wl_style([c for _i, c in _wl_codes(core + tail)], style)
            ar = ask(text) if not i % 2 and not live_skip_text(_WL_CODE.sub("", text)) else ""
            if not has_arabic(ar or ""):
                out.append(part)
                continue
            changed = True
            rows, k = ar.split("\n"), 1.0
            if len(parts) == 1 and adv and w > 0:
                plain = [_WL_CODE.sub("", r) for r in text.split("\n")]
                # حروف خط اللعبة نفسه (المسافة واللاتينية والأرقام) لا نعرف عرضها: متوسطها من الأصل الذي رُسم
                other = min(size, max(size / 5.0, w / float(max(1, max(len(r.encode("cp932", "replace")) for r in plain)))))

                def width(s):
                    s = reshape(_WL_CODE.sub("", s))
                    return sum(cell * adv[c] if c in adv and c in S4_MAP else 0 if _is_harakah(c) else other for c in s)
                rows, k = wolf_live_fit(ar, limit, most, width, plain)
                # جملة في مربع: يبدأ العربي من يمين المربع. اسم أو زر: يبقى مكان أصله
                if not align and (len(rows) > 1 or limit >= 10 * size):
                    wide = limit
            code = _wl_size(int(round(size * k))) if k < 1 else b""
            right = _WL_ALIGN[align] if len(parts) == 1 else b""
            out.append(head + code + b"\n".join(right + _wl_encode(_wl_visual(r), codes) for r in _wl_carry(rows)) + tail)
        return (b"".join(out), wide) if changed else (b"", 0)

    def post(self, body, gid, box, lead=""):
        """طلب من اللعبة: يترجم وينتظر، ثم يحفظ بجانبها لتظهر فوراً في المرة القادمة ولو كان البرنامج مغلقاً."""
        root = self.root(gid)
        try:
            box = [int(v) for v in (box or "").split()]
        except ValueError:
            box = []
        if len(box) != 7 or box[5] not in (0, 1, 2):
            box = [0, 0, 0, 0, 1, 0, 0]
        lead = bytes.fromhex(lead) if re.fullmatch(r"(?:[0-9a-f]{2})*", lead or "") else b""
        ar, wide = self.reply(body, root, box, self.asker(root, self.live.translate), lead)
        if ar and root:
            with _WL_LOCK:
                try:
                    with open(os.path.join(root, WOLF_LIVE_BOXES), "a", encoding="utf-8") as f:
                        f.write(json.dumps([body.hex()] + box + [lead.hex()]) + "\n")
                    with open(os.path.join(root, WOLF_LIVE_DAT), "ab") as f:
                        f.write((b"" if f.tell() else WOLF_LIVE_MAGIC) + _wl_record(body, ar, wide))
                except OSError:
                    pass
        return ar, wide

    def rebuild(self, root):
        """قبل فتح اللعبة: يكتب المحفوظ من جديد بأحدث ترجمة (بعد التعديل أو التحسين) وبما عُرف عن كل مربع."""
        rows = {r[0]: r for r in _wl_boxes(root)}
        self.places.pop(root, None)
        self.casts.pop(root, None)
        out, n = [WOLF_LIVE_MAGIC], 0
        for key, *box, lead in rows.values():
            try:
                body = bytes.fromhex(key)
                ar, wide = self.reply(body, root, box, self.asker(root, self.live.peek), bytes.fromhex(lead))
            except Exception:  # noqa
                continue
            if ar:
                out.append(_wl_record(body, ar, wide))
                n += 1
        if n:  # ذاكرة الترجمة مُسحت: يبقى المحفوظ كما هو
            p = os.path.join(root, WOLF_LIVE_DAT)
            with _WL_LOCK:
                with open(p + ".tmp", "wb") as f:
                    f.write(b"".join(out))
                os.replace(p + ".tmp", p)
        return n


# حقل اسم الشخصية في قاعدة النظام الأساسي («主人公ステータス»)، باليابانية وفي نسخ المحرك الإنجليزية
_WL_NAME_FIELD = re.compile(r"(?:キャラ名|キャラクター名|主人公名|(?:chara(?:cter)?|hero)(?:'s)?[ _]?name)", re.I)
_WL_SPEAKER = re.compile(r"(?=.*[A-Za-z]{2})[A-Za-z0-9][A-Za-z0-9 .'\-]{1,29}")


def _wolf_db_files(root):
    """(CDataBase.dat، ‎.project‎) كما كانت قبل التعريب، أو None. أرشيف كبير لا يُفك لأجلها أثناء اللعب."""
    got = []
    for name in ("CDataBase.dat", "CDataBase.project"):
        for d in (os.path.join(root, BACKUP_DIR, "Data"), os.path.join(root, "Data"), _wolf_parked(root)):
            try:
                with open(os.path.join(d, "BasicData", name), "rb") as f:
                    got.append(f.read())
                break
            except OSError:
                continue
    if len(got) < 2:
        arcs = [os.path.join(b, *p) for b in (os.path.join(root, BACKUP_DIR), root) for p in (("Data", "BasicData.wolf"), ("BasicData.wolf",), ("Data.wolf",))]
        if any(os.path.isfile(a) and os.path.getsize(a) < 32 << 20 for a in arcs):
            got = [wolf_original_bytes(root, "Data/BasicData/" + n) for n in ("CDataBase.dat", "CDataBase.project")]
    return got if len(got) == 2 and all(got) else None


def wolf_speakers(root):
    """أسماء الشخصيات كما تكتبها اللعبة فوق الحوار، من قاعدتها نفسها."""
    try:
        db, project = _wolf_db_files(root) or (b"", b"")
        enc = "cp932" if wolf_sjis(db) else "utf-8"
        got = [db[q + 4:q + 3 + ln].decode(enc, "replace").strip() for q, ln, field in _wolf_db_strings(db, _wolf_project_fields(project, enc))
               if ln > 1 and _WL_NAME_FIELD.fullmatch(field or "")]
    except Exception:  # noqa
        return []
    return [n for n in dict.fromkeys(got) if _WL_SPEAKER.fullmatch(n)][:120]


def wolf_cast(root, ask=False):
    """{اسم الشخصية: بالعربي، أو "" إن لم يُعرف بعد}. ما كتبه اللاعب أولاً، ثم قاموس اللعبة، ثم speakers_ar مرة واحدة لكل اسم."""
    saved = speakers_load(root)
    names = list(dict.fromkeys(list(saved) + (wolf_speakers(root) if ask or not saved else [])))
    new = [n for n in names if not saved.get(n)]
    if new:
        got = {}
        try:
            got = speakers_ar(new) if ask else {}
        except Exception:  # noqa
            pass  # الشبكة: نحاول في المرة القادمة
        saved.update({n: got.get(n, "") for n in new})
        speakers_save(root, saved)
    pairs, mine = {x[0]: x[1] for x in names_load(root)}, manual_load(root)
    return {n: mine.get(n) or pairs.get(n) or ar for n, ar in saved.items()}


def _wl_speaker(line):
    return re.sub(r"\s*[:：]$", "", _WL_CODE.sub("", line).strip())


def _wl_named(text, cast, ask):
    """الترجمة والاسم وحده في سطره (كل النص، أو السطر الأول فوق الحوار) يُكتب اسماً لا كلمة. None: اسم لم يُعرف بعد."""
    first, nl, rest = text.partition("\n")
    name = _wl_speaker(first)
    if name not in cast or name not in first:
        return ask(text)
    if not cast[name]:
        return None
    if nl and not live_skip_text(_WL_CODE.sub("", rest)):
        rest = _wl_named(rest, cast, ask)
        if not rest:
            return None
    return first.replace(name, cast[name]) + nl + rest


def _wl_record(body, ar, wide):
    import struct
    return struct.pack("<iii", len(body), len(ar), wide) + body + ar


def _wl_boxes(root):
    out = []
    try:
        with open(os.path.join(root, WOLF_LIVE_BOXES), encoding="utf-8", errors="replace") as f:
            for ln in f:
                try:
                    r = json.loads(ln)
                    if len(r) == 9 and isinstance(r[0], str) and isinstance(r[8], str) and all(isinstance(v, int) for v in r[1:8]) and r[6] in (0, 1, 2):
                        out.append(r)
                except (ValueError, TypeError):
                    continue  # سطر انقطعت كتابته
    except OSError:
        pass
    return out


def _wl_memory(root):
    return os.path.join(root, BACKUP_DIR, "memory.json")


def wolf_live_texts(root):
    """نصوص ظهرت أثناء اللعب كما طُلبت ترجمتها: [النص]، ومعها {اسم المتحدث: بالعربي}. الاسم فوق الحوار نص مستقل عنه."""
    cast, seen, names = wolf_cast(root), {}, {}

    def note(t):
        if not live_skip_text(_WL_CODE.sub("", t)):
            seen[t] = 1

    def ask(text):
        for n in map(_wl_speaker, text.split("\n")):
            if cast.get(n):
                names[n] = cast[n]
        return _wl_named(text, cast, note)
    w = WolfLive(None)
    for key, *box, lead in _wl_boxes(root):
        try:
            w.reply(bytes.fromhex(key), None, box, ask, bytes.fromhex(lead))
        except Exception:  # noqa
            continue
    return list(seen), names


def wolf_live_add(info, proj):
    """ما فات تعريب الملفات وظهر أثناء اللعب يدخل «مراجعة الترجمة» مع نصوص الملفات، فيصله القاموس والتحسين مثلها. ملفه بلا
    handler: لا يُكتب في ملفات اللعبة، بل يُحفظ في memory.json ومنها يأخذ WolfLive."""
    root = info["root"]
    if not os.path.isfile(os.path.join(root, WOLF_LIVE_BOXES)):
        return
    if not proj.files:
        proj.memory.update(tr_load(_wl_memory(root)))
    have, mine, shared = set(proj.sources()), manual_load(root), None
    texts, names = wolf_live_texts(root)
    keep = []
    for t in list(names) + [t for t in texts if t not in names]:
        if t in have:
            continue
        ar = mine.get(t) or names.get(t) or proj.memory.get(t)
        if not ar:
            shared = _live_memory() if shared is None else shared
            ar = live_saved(shared, t)
        if ar:  # بلا ترجمة بعد (مُسحت الذاكرة المشتركة): تُطلب حين تظهر في اللعبة
            keep.append(t)
            proj.memory[t] = ar
    if keep:
        proj.files.append({"path": root, "root": root, "handler": None, "entries": [(str(i), t) for i, t in enumerate(keep)]})


def wolf_live_settle(info, proj, cfg, cb, top):
    """بعد إغلاق اللعبة: ما تُرجم أثناءها لأول مرة يمر بما تمر به ترجمة الملفات: «بلا تلطيف»، ثم دوره في تحسين الذكاء الاصطناعي إن
    كان يعمل لهذه اللعبة. ثم يُحفظ معها. يعيد عدد الجديد.
    top: مجلدها في المكتبة، وقد يكون أعلى من مجلد مشغّلها."""
    root = info["root"]
    live = [f for f in proj.files if f.get("handler") is None]
    if info.get("engine") != "wolf" or not live:
        return 0
    saved, mine = tr_load(_wl_memory(root)), manual_load(root)
    new = {t: proj.memory[t] for f in live for _i, t in f["entries"] if t not in saved and t not in mine}
    if not new:
        return 0
    before = dict(proj.memory)
    _strength_step(proj, cfg, cb, top, new)
    saved.update({t: proj.memory[t] for t in new})
    _wl_save(root, saved)
    _glossary_write(top, cfg, {s: (before.get(s), t) for s, t in proj.memory.items() if s not in new and before.get(s) != t},
                    Callbacks(log=lambda m: None, status=lambda m: None))
    e, drafts = lib_get(top) or {}, drafts_load(top)
    ai = e.get("refined_with") if e.get("refined_with") != "chat" else None
    if refine_enabled(top) and (drafts or ai or e.get("refine_provider") or fast_first_enabled(cfg)):
        drafts_save(top, drafts | (set(new) - refused_load(top) - set(wolf_cast(root))))
        if ai and not e.get("refine_provider"):
            lib_set(top, refine_provider=ai)
    wolf_live_refresh(root)
    return len(new)


def _wl_save(root, memory):
    proj = Project()
    proj.memory = memory
    os.makedirs(os.path.join(root, BACKUP_DIR), exist_ok=True)
    proj.save_memory(_wl_memory(root))


def wolf_live_refresh(root):
    """بعد حفظ ترجمة اللعبة: يكتب المحفوظ بجانبها الآن، فيظهر التعديل حين تُفتح ولو من Steam والبرنامج مغلق."""
    srv = LiveServer.current
    if srv is not None and os.path.isfile(os.path.join(root, WOLF_LIVE_BOXES)):
        srv.wolf.rebuild(root)


def wolf_live_id(root):
    import hashlib
    return hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12]


def wolf_live_roots(path):
    """مجلدات هذه اللعبة التي فيها الإضافة (مجلد المكتبة، أو مجلد مشغّلها داخله)."""
    if not path or not os.path.isdir(path):
        return []
    subs = [path]
    try:
        subs += [os.path.join(path, n) for n in sorted(os.listdir(path)) if os.path.isdir(os.path.join(path, n))]
    except OSError:
        pass
    return [d for d in subs if os.path.isfile(os.path.join(d, WOLF_LIVE_INI)) and os.path.isfile(os.path.join(d, "winmm.dll"))]


def wolf_live_why_not(root):
    """لماذا لا تعمل الترجمة أثناء اللعب في هذه اللعبة، أو "" إن كانت تعمل. الشك = لا نضع شيئاً."""
    import struct
    exe = next((os.path.join(root, n) for n in sorted(os.listdir(root)) if n.lower() == "game.exe"), None)
    if not exe:
        return "لا يوجد Game.exe"
    with open(exe, "rb") as f:
        b = f.read(4096)
    at = struct.unpack_from("<I", b, 0x3c)[0] if b[:2] == b"MZ" and len(b) >= 0x40 else 0
    if b[at:at + 6] != b"PE\0\0\x4c\x01":
        return "مشغّلها ليس 32 بت"
    if os.path.isfile(os.path.join(root, "winmm.dll")) and not os.path.isfile(os.path.join(root, WOLF_LIVE_INI)):
        return "فيها winmm.dll من إضافة أخرى"
    gd = os.path.join(root, "Data", "BasicData", "Game.dat")
    try:
        with open(gd, "rb") as f:
            b = f.read()
    except OSError:
        b = wolf_original_bytes(root, "Data/BasicData/Game.dat") or b""
    if len(b) < 0x20 or not wolf_sjis(b):
        return "إصدار المحرك ليس 2.x"
    if _wu32(b, 0x0a) > WOLF_LANG and b[0x0e + WOLF_LANG] > 1:  # انظر install_wolf_font: المحرك يكسر الرمز المزدوج
        return "لغة النص في Game.dat تكسر الحروف"
    return ""


def _wl_write_ini(root, path=None):
    with open(os.path.join(root, WOLF_LIVE_INI), "w", encoding="ascii") as f:
        f.write("[live]\non=1\nport=%d\nface=%s\ngame=%s\n" % (LIVE_PORT if live_tr_on(path or root) else 1, WOLF_LIVE_FACE, wolf_live_id(root)))


def install_wolf_live(info, log=print):
    """يضع إضافة الترجمة أثناء اللعب بجانب اللعبة. «استرجاع الأصل» يزيل كل ملفاتها، ولا يتغير ملف من ملفات اللعبة."""
    import shutil
    root = info["root"]
    why = wolf_live_why_not(root)
    if why:
        log("WOLF: بلا ترجمة أثناء اللعب (%s)" % why)
        return False
    if not _ensure_module("fontTools", "fonttools", log):
        log("WOLF: بلا ترجمة أثناء اللعب (تعذر تجهيز fontTools لقياس النص)")
        return False
    src, _fam = _rgss_font(log)
    if not src:
        return False
    dll = _fresh_file(WOLF_LIVE_URL, "arabizer_wolf_winmm.dll", b"MZ")
    _record_installed(root, list(WOLF_LIVE_FILES))
    _ttf_rename(src, os.path.join(root, WOLF_LIVE_FONT), WOLF_LIVE_FACE)
    _wl_write_ini(root)
    wolf_live_reset(root)
    shutil.copyfile(dll, os.path.join(root, "winmm.dll"))
    proton_dll_override(root, ["winmm"], log)  # Steam Deck: تعمل ولو فُتحت اللعبة من Steam والبرنامج مغلق
    log("WOLF: أُضيفت الترجمة أثناء اللعب")
    return True


def wolf_live_reset(root):
    """ينسى حارس الأعطال ما سبق: أُعيد التعريب، أو ضغط اللاعب الزر، أو أوقف البرنامج اللعبة بنفسه."""
    try:
        os.remove(os.path.join(root, WOLF_LIVE_RUN))
    except OSError:
        pass


def wolf_live_before_run(path, live=None):
    """قبل فتح اللعبة: يجدّد المحفوظ والإعداد. يعيد True إن أوقف حارس الأعطال الإضافة (توقفت اللعبة مرتين معها)."""
    stopped = False
    for root in wolf_live_roots(path):
        _wl_write_ini(root, path)
        if live is not None:
            live.wolf.rebuild(root)
        try:
            with open(os.path.join(root, WOLF_LIVE_RUN)) as f:
                stopped = f.read(1) >= "2" or stopped
        except OSError:
            pass
    return stopped
