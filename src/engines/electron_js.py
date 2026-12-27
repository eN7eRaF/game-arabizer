# @arabizer-part indent=0
# =====================================================================
# ألعاب Electron بنصوص داخل JavaScript (Son of Asia: resources/app/js/*.js)
# =====================================================================
# كل مشهد دالة تبني صفحة HTML بنصوص ثابتة: returnPage += `<p>Me: Hello ${$XJ.name}</p>`;
# نترجم النص بين الوسوم فقط داخل النصوص الثابتة (لا أسماء الملفات ولا المعرّفات في onclick وما شابه)،
# ونحمي ${...} بعلامات {0} {1} فتعود كما هي. المتصفح (Chromium) يشكّل العربية بنفسه.
_EJ_SEG = re.compile(r'(?:^|>|\x03)([^<>\x03]+)(?=<|\x03|$)')
_EJ_CJK = re.compile(r"[぀-ヿ一-鿿]")
ELECTRON_CSS = ("\n/* arabizer: كل فقرة باتجاه لغتها (العربية من اليمين) */\n"
                "#main p, #main a, #main div, #main span, #main li, #main td, #extra p "
                "{ unicode-bidi: plaintext; }\n")
_EJ_REGEX_PREV = set("(,=:[!&|?{};+-*%<>~^")


def _ej_skip_regex(t, i):
    """/…/flags (تعبير منتظم): نتخطاه حتى لا تُقرأ علامات التنصيص بداخله بداية نص."""
    j, n, cls = i + 1, len(t), False
    while j < n and t[j] != "\n":
        c = t[j]
        if c == "\\":
            j += 2
            continue
        if c == "[":
            cls = True
        elif c == "]":
            cls = False
        elif c == "/" and not cls:
            j += 1
            while j < n and (t[j].isalnum() or t[j] == "_"):
                j += 1
            return j
        j += 1
    return i + 1  # ليس تعبيراً منتظماً (قسمة)


def _ej_code_end(t, i, n):
    """من موضع داخل كود حتى «}» المطابقة (لـ ${…})؛ يتخطى النصوص والتعليقات. يعيد موضع «}»."""
    depth = 0
    prev = "("
    while i < n:
        c = t[i]
        if c in "\"'`":
            i = _ej_lit_end(t, i, n)
            prev = "a"
            continue
        if c == "/" and i + 1 < n and t[i + 1] == "/":
            k = t.find("\n", i)
            i = n if k < 0 else k
            continue
        if c == "/" and i + 1 < n and t[i + 1] == "*":
            k = t.find("*/", i + 2)
            i = n if k < 0 else k + 2
            continue
        if c == "/" and prev in _EJ_REGEX_PREV:
            i = _ej_skip_regex(t, i)
            prev = "a"
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            if depth == 0:
                return i
            depth -= 1
        if not c.isspace():
            prev = c
        i += 1
    return n


def _ej_lit_end(t, i, n):
    """نهاية نص ثابت يبدأ عند i (بعد علامة الإغلاق)؛ قوالب `…${…}…` المتداخلة محسوبة."""
    q = t[i]
    j = i + 1
    while j < n:
        c = t[j]
        if c == "\\":
            j += 2
            continue
        if c == q:
            return j + 1
        if q != "`" and c == "\n":
            return j + 1  # نص غير مغلق: لا نتجاوز السطر
        if q == "`" and c == "$" and j + 1 < n and t[j + 1] == "{":
            j = _ej_code_end(t, j + 2, n) + 1
            continue
        j += 1
    return n


def _ej_literals(t, a, b):
    """النصوص الثابتة في نطاق كود [a, b) (الأعلى مستوى فقط): [(البداية، النهاية)]."""
    out, i, prev = [], a, "("
    while i < b:
        c = t[i]
        if c in "\"'`":
            e = _ej_lit_end(t, i, b)
            out.append((i, e))
            i, prev = e, "a"
            continue
        if c == "/" and i + 1 < b and t[i + 1] == "/":
            k = t.find("\n", i, b)
            i = b if k < 0 else k
            continue
        if c == "/" and i + 1 < b and t[i + 1] == "*":
            k = t.find("*/", i + 2, b)
            i = b if k < 0 else k + 2
            continue
        if c == "/" and prev in _EJ_REGEX_PREV:
            i = _ej_skip_regex(t, i)
            prev = "a"
            continue
        if not c.isspace():
            prev = c
        i += 1
    return out


def _ej_split_template(t, s, e):
    """قالب `…` ← (النص مع ${…} مقنّعة، [(بداية التعبير، نهايته) بمواضع الملف]، [أيها فيه نصوص]).
    التعبير الذي بداخله نص ثابت يحوي كلاماً («صعب») يصير حدّاً للمقاطع، فتُترجم نصوصه الداخلية وحدها."""
    out, exprs, hard, j = [], [], [], s + 1
    while j < e - 1:
        c = t[j]
        if c == "\\":
            out.append(t[j:j + 2])
            j += 2
            continue
        if c == "$" and t[j + 1:j + 2] == "{":
            k = _ej_code_end(t, j + 2, e - 1)
            exprs.append((j, k + 1))
            inner = any(("<" in t[x:y] and re.search(r"[A-Za-z]{2}", t[x:y])) or
                        re.search(r"[A-Za-z]{2,}\s+[A-Za-z]{2,}", t[x:y]) for x, y in _ej_literals(t, j + 2, k))
            hard.append(inner)
            idx = len(exprs) - 1
            out.append(("\x03%d\x03" if inner else "\x00%d\x00") % idx)
            j = k + 1
            continue
        out.append(c)
        j += 1
    return "".join(out), exprs, hard


_EJ_NAME = re.compile(r"[A-Z][\w'’-]*(?: [A-Z][\w'’-]*){0,3}(?: ?\([^()]{1,40}\))?$")  # Kaede Karen (Stepmother)


def _ej_logic_literal(t, s, e):
    """نص يُقارَن به أو مفتاح كائن أو فهرس: جزء من منطق اللعبة لا من كلامها."""
    before, after = t[max(0, s - 8):s].rstrip(), t[e:e + 8].lstrip()
    key = after.startswith(":") and before.endswith(("{", ","))  # {"مفتاح": …} لا «شرط ? `أ` : `ب`»
    index = before.endswith("[") and re.search(r"[\w$\])]\s*\[$", t[max(0, s - 40):s])  # obj["…"] لا ["…", …]
    return bool(key or index or before.endswith(("==", "!=", "case")) or after.startswith(("==", "!=")) or
                re.search(r"\.(?:get|has|includes|indexOf|startsWith|endsWith)\($", before))


def electron_logic_values(paths):
    """كل نص يُقارَن به أو يُستخدم مفتاحاً في ملفات اللعبة: لا يُترجم في أي ملف (يُسنَد هنا ويُقارَن هناك)."""
    vals = set()
    for p in paths:
        try:
            t, _ = _read_text(p)
        except (OSError, UnicodeError):
            continue

        # ملف مفاتيح (أسماء ← صور): كل نصوصه منطق. أما bundled-save-english فترجمات عرض لحفظ جاهز: لا يُلمس
        # لكن نصوصه لا تمنع ترجمة النص نفسه في المشاهد (كانت تُبقي ~200 سطر بالإنجليزي بلا داعٍ)
        every = os.path.basename(p) == "npc-portrait-key.cjs"

        def visit(a, b):
            for s, e in _ej_literals(t, a, b):
                if every or _ej_logic_literal(t, s, e):
                    vals.add(t[s + 1:e - 1])
                if t[s] == "`":
                    for (x, y), h in zip(*_ej_split_template(t, s, e)[1:]):
                        visit(x + 2, y - 1)
        visit(0, len(t))
    return vals


def _ej_unescape(s, q):
    return s.replace("\\" + q, q).replace("\\\\", "\\") if q != "`" else s.replace("\\`", "`").replace("\\\\", "\\")


def _ej_escape(s, q):
    s = s.replace("\\", "\\\\")
    if q == "`":
        return s.replace("`", "\\`").replace("${", "\\${")
    return s.replace(q, "\\" + q).replace("\n", "\\n")


def _ej_prose(t):
    t = t.strip()
    return bool(t) and re.search(r"[A-Za-z]{2}", t) and not _EJ_CJK.search(t) and \
        not re.fullmatch(r"[\w./\\-]+\.(?:js|png|jpe?g|gif|webp|mp4|mp3|ogg|wav|css|html)", t) and \
        not re.fullmatch(r"[a-z_$][\w$]*(?:\.[\w$]+)*", t)  # معرّف أو اسم متغير


class ElectronJsHandler(Handler):
    """نصوص مشاهد لعبة Electron: النص بين الوسوم في النصوص الثابتة، وجمل كاملة بلا وسوم.
    النصوص داخل ${…} (قوالب متداخلة) تُعالج كنصوص مستقلة بمواضعها في الملف."""
    name = "Electron (JavaScript)"

    def _segs(self, t, s, e):
        """مقاطع نص ثابت واحد [s, e): قائمة قواميس، والنطاقات الداخلية (${…} الصعبة) لمعالجتها مستقلة."""
        q = t[s]
        if _ej_logic_literal(t, s, e) or t[s + 1:e - 1] in getattr(self, "logic_values", ()):
            return q, t[s + 1:e - 1], [], [], []  # نص يُقارَن أو مفتاح (هنا أو في ملف آخر): ترجمته تغيّر منطق اللعبة
        before = t[max(0, s - 8):s].rstrip()
        if q == "`":
            masked, exprs, hard = _ej_split_template(t, s, e)
        else:
            masked, exprs, hard = t[s + 1:e - 1], [], []
        inner = [(x + 2, y - 1) for (x, y), h in zip(exprs, hard) if h]
        if "<" in masked or ">" in masked or "\x03" in masked:
            spans = [(m.start(1), m.end(1)) for m in _EJ_SEG.finditer(masked)]
        elif re.search(r"[A-Za-z]{2,}\s+[A-Za-z]{2,}", masked) and not _EJ_NAME.match(masked) and \
                not re.search(r"\.(?:name|id|key|type)\s*=$", before):
            # جملة بلا وسوم: حوار يُسند لمتغير أو في قائمة أو يُعاد (5.93.1 — كانت تُستثنى فبقي نحو ألف سطر).
            # الأسماء («Eikawa Noa (Bar Deacon)») و .name = … لا تُترجم: تُقارَن وتُحفظ في الحفظ وتُربط بها الصور
            spans = [(0, len(masked))]
        else:
            spans = []
        out = []
        for k, (a, b) in enumerate(spans):
            seg = masked[a:b]
            # «${$XJ.name}: …» و«…❤${$SC.love}»: المتغير في أول المقطع أو آخره يبقى خارج الترجمة (لا يضيع منها)
            pm = re.match(r"\s*(?:\x00\d+\x00\s*)+[:：]?\s*", seg)
            if pm and pm.end() < len(seg):
                a += pm.end()
                seg = seg[pm.end():]
            sm = re.search(r"\s*(?:\x00\d+\x00\s*)+$", seg)
            if sm and sm.start() > 0:
                b -= len(seg) - sm.start()
                seg = seg[:sm.start()]
            core = seg.strip()
            if not _ej_prose(re.sub(r"\x00\d+\x00", "", core)):
                continue
            ids = [int(x) for x in re.findall(r"\x00(\d+)\x00", core)]
            txt_ = re.sub(r"\x00(\d+)\x00", lambda mm: "{%d}" % ids.index(int(mm.group(1))), core)
            out.append({"id": "%d:%d" % (s, k), "k": k, "a": a, "b": b, "text": _ej_unescape(txt_, q),
                        "lead": seg[:len(seg) - len(seg.lstrip())], "tail": seg[len(seg.rstrip()):],
                        "ids": ids})
        return q, masked, exprs, out, inner

    def _prepare(self, path):
        """قيم المنطق من كل ملفات اللعبة (مرة لكل مجلد): ما يُقارَن في ملف لا يُترجم في غيره."""
        norm = path.replace(os.sep, "/")
        i = norm.rfind("/resources/app/")
        if i < 0:
            self.logic_values = set()
            return
        app = path[:i + len("/resources/app")]
        cache = ElectronJsHandler.__dict__.get("_logic_cache")
        if cache is None:
            cache = {}
            ElectronJsHandler._logic_cache = cache
        if app not in cache:
            files = []
            for sub in ("js", "game"):
                d = os.path.join(app, sub)
                if os.path.isdir(d):
                    files += [os.path.join(d, n) for n in os.listdir(d) if n.endswith((".js", ".cjs"))]
            cache[app] = electron_logic_values(files)
        self.logic_values = cache[app]

    def _walk(self, t, a, b, fn):
        for s, e in _ej_literals(t, a, b):
            fn(s, e)

    def extract(self, path):
        self._prepare(path)
        t, _ = _read_text(path)
        res = []

        def visit(s, e):
            _q, _m, _ex, items, inner = self._segs(t, s, e)
            res.extend((it["id"], it["text"]) for it in items)
            for x, y in inner:
                self._walk(t, x, y, visit)
        self._walk(t, 0, len(t), visit)
        return res

    def _render(self, t, s, e, tr):
        """النص الثابت [s, e) بعد الترجمة (مع النصوص الداخلية في ${…} الصعبة)."""
        q, masked, exprs, items, _inner = self._segs(t, s, e)
        for it in sorted(items, key=lambda x: -x["a"]):
            tx = tr.get(it["id"])
            if tx is None or any("{%d}" % i not in tx for i in range(len(it["ids"]))):
                continue  # بلا ترجمة، أو أضاعت متغيراً: نبقي الأصل (وإلا يظهر نص ناقص أو يتعطل المشهد)
            tx = _ej_escape(tx, q)
            for i in range(len(it["ids"])):
                tx = tx.replace("{%d}" % i, "\x01%d\x01" % i)
            for i, orig in enumerate(it["ids"]):
                tx = tx.replace("\x01%d\x01" % i, "\x00%d\x00" % orig)
            masked = masked[:it["a"]] + it["lead"] + tx + it["tail"] + masked[it["b"]:]

        def expr(mm):
            x, y = exprs[int(mm.group(1))]
            if mm.group(0)[0] == "\x03":  # تعبير فيه نصوص: نترجم نصوصه الداخلية
                return "${" + self._render_code(t, x + 2, y - 1, tr) + "}"
            return t[x:y]
        body = re.sub(r"[\x00\x03](\d+)[\x00\x03]", expr, masked) if exprs else masked
        return q + body + q

    def _render_code(self, t, a, b, tr):
        parts, last = [], a
        for s, e in _ej_literals(t, a, b):
            parts.append(t[last:s])
            parts.append(self._render(t, s, e, tr))
            last = e
        parts.append(t[last:b])
        return "".join(parts)

    def write(self, path, out_path, tr):
        self._prepare(path)
        t, bom = _read_text(path)
        _write_text(out_path, self._render_code(t, 0, len(t), tr), bom)


ELECTRON_SKIP = ("npc-portrait-key.cjs", "bundled-save-english.cjs")  # أسماء مفاتيح للصور / قراءة ملفات الحفظ
ELECTRON_GAME_TEXT = ("english-display.cjs", "item-display.cjs", "missing-person-cases.cjs",
                      "police-call-transcripts.cjs")  # نصوص العرض: الأماكن، الأدلة، الأغراض، القضايا


def electron_text_files(app):
    """ملفات نصوص اللعبة: مشاهد js/*.js و js/*.cjs، وملفات العرض في game/، مرتبة."""
    out = []
    d = os.path.join(app, "js")
    if os.path.isdir(d):
        out += [os.path.join(d, n) for n in os.listdir(d) if n.endswith((".js", ".cjs")) and n not in ELECTRON_SKIP]
    g = os.path.join(app, "game")
    out += [os.path.join(g, n) for n in ELECTRON_GAME_TEXT if os.path.isfile(os.path.join(g, n))]
    return sorted(out)


def electron_has_arabic(app):
    """هل في كود اللعبة لغة عربية كاملة (مئات الجمل)؟ ألعاب بحزمة واحدة متعددة اللغات (Vite: dist/assets/index-*.js،
    My 4 Housemates) تحمل العربية مع غيرها ويختارها اللاعب من الإعدادات. كلمات عربية عابرة لا تكفي."""
    if not os.path.isdir(app):
        return False
    budget, hits = 40 << 20, 0
    for dp, dns, fns in os.walk(app):
        dns[:] = [x for x in dns if x != "node_modules" and not x.startswith(".")]
        if dp[len(app):].count(os.sep) >= 3:
            dns[:] = []
        for n in fns:
            if not n.endswith((".js", ".cjs", ".mjs", ".json")):
                continue
            p = os.path.join(dp, n)
            try:
                size = os.path.getsize(p)
                if size > 16 << 20 or size > budget:
                    continue
                budget -= size
                with open(p, encoding="utf-8", errors="replace") as f:
                    hits += len(re.findall(r"[\u0600-\u06ff]{2,}(?: [\u0600-\u06ff]{2,})+", f.read()))
            except OSError:
                continue
            if hits >= 200:
                return True
    return False


def install_electron_css(info, log=print):
    """فقرات عربية من اليمين: سطر CSS في ملف تنسيق اللعبة (الأصل في النسخة الاحتياطية)."""
    for css in info.get("electron_css") or []:
        try:
            with open(css, encoding="utf-8", errors="replace") as f:
                cur = f.read()
            if "arabizer:" not in cur:
                with open(css, "a", encoding="utf-8") as f:
                    f.write(ELECTRON_CSS)
                log("Electron: اتجاه الفقرات العربية من اليمين (%s)" % os.path.basename(css))
        except OSError as e:
            log("تعذر تعديل %s: %s" % (css, e))


# ---------------- Cocos Creator (داخل Electron/NW.js): ملفات assets/*/import/*.json ----------------
# بعض الألعاب (Village Rhapsody / 乡村狂想曲) تخفي ملفات JSON بـ XOR: يبدأ الملف بالمفتاح نفسه نصاً
# («qingyoo0316») ثم البيانات بعده مشفّرة به. ليست حماية نسخ: المفتاح مكتوب في رأس كل ملف.
def _xor_key(body, key):
    """XOR سريع بمفتاح متكرر (تحويل لعدد كبير بدل حلقة بايت بايت: ملفات بالميغابايت)."""
    if not body:
        return b""
    k = len(key)
    stream = (key * (len(body) // k + 1))[:len(body)]
    return (int.from_bytes(body, "big") ^ int.from_bytes(stream, "big")).to_bytes(len(body), "big")


def cocos_xor_decode(data):
    """يعيد (المفتاح، النص) لملف JSON مخفي بمفتاح في رأسه، أو (None، data) إن كان عادياً."""
    if not data or data[:1] in (b"[", b"{"):
        return None, data
    n = 0
    while n < min(len(data), 40) and 0x21 <= data[n] < 0x7f:
        n += 1
    for k in range(n, 3, -1):
        key = data[:k]
        body = data[k:]
        head = bytes(b ^ key[i % k] for i, b in enumerate(body[:64]))
        if head[:1] in (b"[", b"{") and all(c in b"\t\n\r" or 0x20 <= c < 0x7f or c >= 0x80 for c in head[:32]):
            out = _xor_key(body, key)
            try:
                json.loads(out.decode("utf-8"))
            except Exception:  # noqa
                continue
            return key, out
    return None, data


def is_cocos_game(root):
    """لعبة Cocos Creator: cocos2d-js*.js مع مجلد assets فيه config*.json."""
    for d in (root, os.path.join(root, "resources", "app"), os.path.join(root, "resources", "app", "game"),
              os.path.join(root, "www"), os.path.join(root, "game")):
        try:
            names = os.listdir(d)
        except OSError:
            continue
        if any(n.startswith("cocos2d-js") and n.endswith(".js") for n in names) and os.path.isdir(os.path.join(d, "assets")):
            return d
    return None


_CJK = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]")
_EN_KEYS = {"en", "en_us", "en-us", "english", "eng"}


def _latin_prose(s):
    return isinstance(s, str) and not _CJK.search(s) and len(re.findall(r"[A-Za-z]", s)) >= 2


class CocosJsonHandler(JsonHandler):
    """Cocos Creator: ملفات cc.JsonAsset (مخفية بـ XOR أو عادية). النص فيها قوائم لغات [صيني، صيني تقليدي،
    إنجليزي، ياباني] أو {cn، en}: نترجم الخانة الإنجليزية ونكتب العربية مكانها (اختر English داخل اللعبة).
    لا نلمس أسماء الهياكل والحركات والملفات (sp.SkeletonData) ولا أي نص بلا مقابل صيني/ياباني بجانبه."""
    name = "Cocos Creator"

    def want(self, parent, key, value, path):
        if not _latin_prose(value):
            return False
        if isinstance(parent, list):
            return 2 <= len(parent) <= 8 and any(isinstance(x, str) and _CJK.search(x) for x in parent) \
                and sum(1 for x in parent if _latin_prose(x)) == 1
        if isinstance(parent, dict):
            return str(key).lower() in _EN_KEYS and any(isinstance(x, str) and _CJK.search(x) for x in parent.values())
        return False

    def _load(self, path):
        with open(path, "rb") as fh:
            raw = fh.read()
        key, data = cocos_xor_decode(raw)
        txt = data.decode("utf-8")
        d = json.loads(txt)
        self._key = key
        # الملف كله ليس جدول نصوص (هياكل حركة، مشاهد): لا نستخرج منه شيئاً
        if not (isinstance(d, list) and len(d) > 3 and "cc.JsonAsset" in json.dumps(d[3])):
            d = []
        return d, txt, ""

    def write(self, path, out_path, tr):
        data, _, _ = self._load(path)
        key = self._key
        for p, _ in list(self._walk(data, [])):
            pid = json.dumps(p, ensure_ascii=False)
            if pid in tr:
                node = data
                for k in p[:-1]:
                    node = node[k]
                node[p[-1]] = tr[pid]
        out = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        with open(out_path, "wb") as fh:
            fh.write(key + _xor_key(out, key) if key else out)


def cocos_text_files(base):
    """ملفات import/*.json في مجلد assets (المحتوى يُفحص عند الاستخراج)."""
    out = []
    for dp, _dn, fn in os.walk(os.path.join(base, "assets")):
        if os.path.basename(dp) == "native" or "/native/" in dp.replace("\\", "/"):
            continue
        out += [os.path.join(dp, n) for n in fn if n.endswith(".json") and not n.startswith("config")]
    return sorted(out)


def is_cocos_json(path):
    p = path.replace("\\", "/")
    return p.endswith(".json") and "/assets/" in p and "/import/" in p
