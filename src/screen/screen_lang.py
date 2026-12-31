# @arabizer-part indent=0
# لغة اللعبة لترجمة الشاشة: تُعرف وحدها ولا يختارها اللاعب. مشتركة بين كل الأنظمة.
#   ملفات اللعبة تقترح، وحروف الشاشة تقرر، والقرار يُحفظ لكل لعبة. اختيار اللاعب في الإعدادات يسبق كل ذلك.
#   سبب الحاجة إليها: قارئ الماك وويندوز يقرأ لغة واحدة تُعطى له، والكورية نموذجها وحده في لينكس وستيم دك.

_LANG_CHARS = (("ja", r"[\u3041-\u30fa\u30fc\uff66-\uff9f]"), ("zh", r"[\u3400-\u9fff]"), ("ko", r"[\uac00-\ud7af]"),
               ("ru", r"[\u0400-\u04ff]"), ("en", r"[A-Za-z\u00c0-\u024f]"))
_LANG_CHARS = [(k, re.compile(rx)) for k, rx in _LANG_CHARS]


def letters_lang(texts):
    """لغة هذه النصوص من حروفها: ja / ko / zh / ru / en (كل ما يُكتب باللاتينية)، أو "" إن لم تكفِ الحروف للحكم."""
    s = " ".join(texts)
    n = {k: len(rx.findall(s)) for k, rx in _LANG_CHARS}
    cjk, many = n["ja"] + n["zh"], 0.4 * n["en"]  # الرمز الآسيوي بنحو حرفين ونصف: HP وSave لا تغلبه
    if n["ko"] >= 3 and n["ko"] >= cjk and n["ko"] >= 0.2 * many:
        return "ko"
    if cjk >= 3 and cjk >= 0.2 * many:
        if n["ja"] >= max(1, 0.1 * cjk):
            return "ja"
        return "zh" if n["zh"] >= 4 else ""
    if n["ru"] >= 6 and n["ru"] >= 0.3 * n["en"]:
        return "ru"
    return "en" if n["en"] >= 8 else ""


def _langs_path():
    return os.path.join(SCREEN_DIR, "langs.json")


def _langs_load():
    try:
        with open(_langs_path(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def screen_lang_get(key):
    v = _langs_load().get(key)
    return v if isinstance(v, str) else ""


def screen_lang_set(key, lang):
    d = _langs_load()
    d[key] = lang
    try:
        os.makedirs(SCREEN_DIR, exist_ok=True)
        with open(_langs_path() + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(_langs_path() + ".tmp", _langs_path())
    except OSError as e:
        screen_log("لغة اللعبة لم تُحفظ: %s" % e)


def game_lang_hint(root, limit=4000):
    """لغة نصوص اللعبة من ملفاتها المقروءة (RPG Maker وRen'Py وTyrano/KiriKiri)، أو "". اقتراح تؤكده الشاشة:
    ملف فيه لغات كثيرة يخطئ. الإنجليزية لا تُقترح: هي البداية أصلاً."""
    seen, texts = 0, []
    for dp, dns, fns in os.walk(root or ""):
        dns[:] = [d for d in dns if d.lower() not in ("tl", "img", "audio", "movie", "movies", "save", "node_modules")
                  and not d.startswith((".", "_")) and d != BACKUP_DIR]
        for fn in fns:
            seen += 1
            if fn == "System.json" or fn.lower().endswith((".ks", ".rpy")):
                try:
                    with open(os.path.join(dp, fn), "rb") as f:
                        texts.append(_game_text(f.read(200000)))
                except OSError:
                    pass
        if seen > limit or len(texts) >= 8:
            break
    s = " ".join(texts)
    if len(re.findall(r"[\u0600-\u06ff]", s)) > 50:  # معرّبة: نصها الأصلي ليس هنا
        return ""
    lang = letters_lang([_LANG_CHARS[-1][1].sub("", s)])  # بلا أسماء الأوامر الإنجليزية في الملفات
    return lang if lang != "en" and sum(len(rx.findall(s)) for k, rx in _LANG_CHARS if k != "en") >= 30 else ""


def _game_text(b):
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return b.decode("utf-16", "ignore")
    try:
        return b.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        if e.start > len(b) - 4:  # الحرف الأخير قُطع عند الحد
            return b[:e.start].decode("utf-8-sig", "ignore")
    return b.decode("cp932", "ignore")  # ألعاب يابانية قديمة


def screen_look(png, backend, lang, other=True):
    """يقرأ الصورة ويعرف لغتها: (الأسطر، اللغة أو ""، هل جُرّب قارئ ثانٍ). lang: ما نظنه الآن.
    other: يُسمح بقارئ ثانٍ (أبطأ) حين لا يقرأ الأول ما على الشاشة."""
    def tell(lines):
        return letters_lang([l["text"] for l in lines if ocr_worth(l["text"])])

    if backend == "vision":
        lines = ocr_vision(png, "detect")
        return lines, tell(lines), False
    if backend == "tesseract" or not rapidocr_available():
        if backend != "winocr":  # Tesseract يعطي حروفاً لاتينية واثقة من نص ياباني: لا يُحكم بها
            lines = ocr_tesseract(png, tess_lang(lang))
            got = tell(lines)
            return lines, got if got == lang else "", False
        best = None
        for lg in dict.fromkeys(([] if lang == "auto" else [lang]) + ["ja", "ko", "zh", "en"]):
            try:
                lines = ocr_windows(png, lg)
            except RuntimeError as e:
                if "NO_WIN_LANG" not in str(e):
                    raise
                continue  # لغة غير مثبتة في ويندوز
            if tell(lines) == lg:
                return lines, lg, True
            best = lines
        if best is None:
            raise RuntimeError("NO_WIN_LANG:%s:" % lang)
        return best, "", True
    raw = rapid_raw(png)
    lines, tried = parse_rapidocr(raw), False
    got, blank = tell(lines), rapid_unread(raw)
    if lang == "ko" or (other and got != "ja" and (blank or not got)):
        # صناديق نص بلا حروف: خط لا يعرفه القارئ، والكورية أولها
        tried = lang != "ko"
        ko = ocr_korean(png, fetch=blank > 0 or lang == "ko")
        if ko and tell(ko) == "ko":
            return ko, "ko", tried
    if backend == "winocr" and got in ("", "en", "ru"):  # المدمج أسرع في هذه، وRapidOCR لا يقرأ الروسية
        try:
            win = ocr_windows(png, lang if lang == "ru" else "en")
            return win, got or tell(win), tried
        except RuntimeError as e:
            screen_log("Windows OCR ← RapidOCR: %s" % e)
    return lines, got, tried


class GameLang:
    """لغة اللعبة في جلسة ترجمة شاشة. read() بدل ocr_image: تقرأ، وتتعلم اللغة مما قرأت حتى تثبت فتُحفظ."""
    LOOK = 25  # بعد أن تثبت: نظرة تتأكد من اللغة كل هذا العدد من القراءات
    LOST = (2, 8, 32, 128, 512)  # قراءات متتالية بلا نص: قد تكون اللغة غير ما حُفظ

    def __init__(self, key, setting="auto", root=None):
        self.key = key
        self.root = root
        self.fixed = (setting or "auto") != "auto"
        self.lang = setting if self.fixed else screen_lang_get(key) or "auto"
        self.sure = self.lang != "auto"
        self.n = 0
        self.empty = 0
        self.blank = False  # في آخر قراءة صناديق نص بلا حروف
        self.votes = {}
        self.bad = 0  # نظرات فشلت (macOS 12 فأقدم لا يعرف هذه اللغات): بعد 3 تكفي القراءة العادية
        self.other_at, self.other_gap = 0, 4  # القارئ الثاني يتباعد كلما لم ينفع

    def _due(self, backend):
        if self.fixed or self.bad >= 3:
            return False
        if self.empty in self.LOST or (self.blank and self.n >= self.other_at):
            return True
        if backend == "winocr":  # نظرته بقارئ آخر أبطأ: قبل أن تثبت اللغة فقط
            return not self.sure and (self.n <= 3 or self.n % 4 == 0)
        return not self.sure or self.n % self.LOOK == 1

    def read(self, png, backend, cut=None):
        self.n += 1
        if self.n == 1 and not self.sure and self.root:
            self.lang = game_lang_hint(self.root) or "auto"
            if self.lang != "auto":
                screen_log("لغة اللعبة من ملفاتها: %s، وتؤكدها الشاشة" % self.lang)
        paras = None
        if self._due(backend):
            try:
                lines, got, tried = screen_look(png, backend, self.lang, self.n >= self.other_at)
                paras = [p for p in merge_lines(lines, cut) if ocr_worth(p["text"])]
                if tried and got != "ko":
                    self.other_at, self.other_gap = self.n + self.other_gap, min(64, self.other_gap * 2)
                self.bad = 0
                self.learn(got, " ".join(p["text"] for p in paras), backend)
            except Exception as e:  # noqa — القراءة العادية فيها بدائل كل نظام
                self.bad += 1
                screen_log("معرفة لغة اللعبة: %s" % e)
        if paras is None:
            paras = ocr_image(png, backend, self.lang, cut)
        self.empty = 0 if paras else self.empty + 1
        self.blank = backend == "rapidocr" and self.lang != "ko" and _RAPID.get("blank", 0) > 0
        return paras

    def learn(self, got, text, backend=""):
        """got: لغة ما قُرئ الآن. لا تثبت إلا بشاشتين مختلفتين، ولا تُترك لغة آسيوية لأجل قائمة إنجليزية."""
        if not got:
            return
        if got == self.lang and self.sure:
            self.votes = {}
            return
        weak = (got == "en" and self.lang not in ("auto", "en")) or (got == "zh" and self.lang == "ja")
        seen = self.votes.setdefault(got, set())
        seen.add(screen_norm(text)[:120])
        if not weak and got != self.lang:
            self.lang, self.sure = got, False
        if len(seen) >= (6 if weak else 2):
            self.lang, self.sure, self.votes = got, True, {}
            screen_lang_set(self.key, got)
            screen_log("لغة اللعبة: %s (من حروف الشاشة)" % got)
            # القارئ الذي لا يلزم هذه اللغة تعود ذاكرته للجهاز
            if got != "ko":
                _KoReader.shut()
            if got == "ko" or (backend == "winocr" and got == "en"):
                _RapidReader.shut()
