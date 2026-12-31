# @arabizer-part indent=0
# سياق ترجمة الشاشة: معنى النص مما حوله على الشاشة، لا منه وحده.
#   خاصية بين الخصائص (Strength، Skill، Will) ليست الفعل المساعد «سوف».
#   خيار يكمل جملة المتكلم («and I...» ثم «...refused») فاعله هو المتكلم، لا الغائب.
#   اسم المتكلم يُكتب بكتابة واحدة في كل الجمل.
#   ما قيل قبل الجملة يصل خدمات الذكاء الاصطناعي، وهي تحسّن المحفوظ في الخلفية (ScreenRefiner).

_STAT_SURE = {"strength", "skill", "skills", "agility", "dexterity", "intellect", "intelligence", "stamina", "vitality",
              "endurance", "constitution", "luck", "wisdom", "charisma", "perception", "accuracy", "evasion", "defense",
              "defence", "attack", "magic", "speed", "health", "mana", "level", "toughness", "willpower", "hp", "mp", "sp"}
# كلمات لها معنى آخر خارج قائمة الخصائص، فلا تُترجم به إلا بين خصائص
_STAT_AR = {"will": "الإرادة", "wits": "الفطنة", "wit": "الفطنة", "might": "البأس", "mind": "العقل", "body": "الجسد",
            "power": "القوة", "charm": "الجاذبية", "focus": "التركيز", "nerve": "الجرأة", "resolve": "العزم", "grit": "الصلابة",
            "sense": "الإدراك", "guard": "الدفاع", "faith": "الإيمان", "grace": "الرشاقة", "reflex": "ردة الفعل",
            "reflexes": "ردة الفعل", "presence": "الحضور", "cunning": "الدهاء", "guile": "الدهاء", "knowledge": "المعرفة",
            "lore": "المعرفة", "courage": "الشجاعة", "fortitude": "الجَلَد"}
_STAT_RX = re.compile(r"^\W*([A-Za-z]{2,12})(\s*[:.]?\s*\d[\d\s/+%.\-]*)?\W*$")


def screen_stats(srcs):
    """{النص: ترجمته} للخصائص المكتوبة بكلمة لها معنى آخر، حين تكون على الشاشة خاصيتان معروفتان غيرها أو أكثر."""
    m = {s: _STAT_RX.match(s) for s in srcs}
    words = {s: x.group(1).lower() for s, x in m.items() if x}
    if len({w for w in words.values() if w in _STAT_SURE}) < 2:
        return {}
    return {s: _STAT_AR[w] + (m[s].group(2) or "").rstrip() for s, w in words.items() if w in _STAT_AR}


def stat_labels(texts, near=8):
    """كذلك لنصوص ملفات اللعبة بترتيبها: «Will» بجانب «Strength» و«Skill» في الكود خاصية، لا «سوف» (تقرير Loren)."""
    out = {}
    for i, s in enumerate(texts):
        m = _STAT_RX.match(s)
        if m and m.group(1).lower() in _STAT_AR:
            out.update({k: v for k, v in screen_stats(texts[max(0, i - near):i + near + 1]).items() if k == s})
    return out


_OPEN_END = re.compile(r"(?:^|[\s,;.])(I|l|1|\||[Ww]e|[Yy]ou|[Hh]e|[Ss]he|[Tt]hey|[Ii]t)\s*(?:\.{2,}|…|-{1,2}|—)[\s\"'”’]*$")
_NO_SUBJECT = set("""i you he she it we they and but or so because that if when while then to with without in on at for from of by
as than not no yes who what why how where which my your his her our their its the a an this these those there here is me him them us
until unless although though since after before into about like nothing maybe perhaps well yes please what let""".split())


def screen_subject(line):
    """الضمير الذي توقفت عنده الجملة («He wanted me to go with him, and I...» ← I)، أو ""."""
    m = _OPEN_END.search((line or "").rstrip())
    return "" if not m else "I" if m.group(1) in "Il1|" else m.group(1).lower()


def screen_choice(src, subject):
    """خيار يكمل جملة المتكلم، وفاعله مكتوب فيه: «...refused» ← «...I refused». لا يكملها ← كما هو."""
    m = re.match(r"^(\s*(?:\.{2,}|…)?\s*)([a-z][a-z'’]*)(?=[\s,.!?…])(.*)$", src or "", re.S)
    if not subject or not m or m.group(2).replace("’", "'") in _NO_SUBJECT:
        return src
    return m.group(1) + subject + " " + m.group(2) + m.group(3)


def name_same_spelling(src, tr, names):
    """اسم المتكلم داخل الجملة بالكتابة التي فوق الحوار نفسها («إيلينور» ← «إلينور»). names: {الاسم: كتابته}."""
    import difflib
    for en, ar in names.items():
        if ar in tr or not re.search(r"(?<!\w)" + re.escape(en) + r"(?!\w)", src):
            continue
        for w in dict.fromkeys(_NAME_AR_WORD.findall(tr)):
            cuts = [n for n in (0, 1, 2) if w[:n] in ("", "و", "ف", "ب", "ل", "ك", "ول", "وب", "فل") and name_tr_plausible(en, w[n:])]
            if cuts:
                pre = w[:max(cuts, key=lambda n: difflib.SequenceMatcher(None, ar, w[n:]).ratio())]
                tr = re.sub(r"(?<!\w)" + re.escape(w) + r"(?!\w)", pre + ar, tr)
                break
    return tr


class ScreenContext:
    """ما تعرفه الجلسة عن المشهد. يُستدعى من خيط الواجهة، وscene() من أي خيط."""
    KEEP = 14  # أسطر الحوار التي تصل النموذج

    def __init__(self):
        self.fixed = {}     # النص ← ترجمته الثابتة على هذه الشاشة
        self.asks = {}      # النص ← ما يُطلب ويُحفظ بدلاً منه
        self.names = {}     # اسم المتكلم ← كتابته
        self.speakers = set()
        self.lines = []     # [(المتكلم، الجملة)] بترتيب ظهورها

    def look(self, paras, wanted=()):
        """النصوص المعروضة الآن. wanted: ما يُطلب الآن ولم يُعرض بعد (نص جديد يُطلب من أول لقطة)."""
        paras = [p for p in paras if not p.get("held") or p["src"] in wanted]
        self.fixed = screen_stats([p["src"] for p in paras])
        groups = screen_groups([(p["x"], p["y"], p["w"], p["h"], p["lh"], p["n"], p["src"], p.get("look")) for p in paras])
        menus = []
        groups = [(kind, [paras[i]["src"] for i in g]) for kind, g in groups]
        goes_on = lambda srcs: all(re.match(r"\s*(?:\.{2,}|…|[a-z])", s) for s in srcs)  # noqa: E731 — تكملات لجملة قبلها
        for kind, srcs in sorted(groups, key=lambda x: goes_on(x[1])):  # الحوار قبل خياراته، ولو رُسمت فوقه
            if kind == "talk":
                who = srcs[0] if len(srcs) > 1 and _speaker_label(srcs[0]) else ""
                if who:
                    self.speakers.add(who)
                elif self.lines and goes_on(srcs) and screen_subject(self.lines[-1][1]):
                    menus += srcs  # تكملات للجملة السابقة بلا أزرار مرسومة: خيارات لا حوار
                    continue
                self._said(who, " ".join(srcs[1:] if who else srcs))
            elif kind in ("left", "center"):
                menus += srcs
        subject = screen_subject(self.lines[-1][1]) if self.lines else ""
        self.asks = {s: a for s, a in ((s, screen_choice(s, subject)) for s in menus) if a != s}

    def _said(self, who, text):
        k = screen_norm(text)
        if not k:
            return
        old = [x for x in self.lines if screen_norm(x[1]) != k]
        if old and k.startswith(screen_norm(old[-1][1])):  # الجملة نفسها وقد اكتملت
            old.pop()
        self.lines = (old + [(who, text)])[-self.KEEP:]

    def scene(self):
        """ما قيل حتى الآن، للنماذج."""
        lines = "\n".join((w + ": " if w else "") + t for w, t in list(self.lines))
        picks = list(self.asks.values())
        return lines + ("\nThe player now chooses how the last line goes on: " + " / ".join(picks) if picks else "")

    def ask(self, src):
        return self.asks.get(src, src)

    def named(self, src, tr):
        """tr كتابة اسم المتكلم src بالعربية؟ تثبت إذن في الجمل التالية."""
        ok = src in self.speakers and name_tr_plausible(src, tr)
        if ok:
            self.names.setdefault(src, tr)
        return ok

    def person(self, src):
        """متكلم اسمه كلمة عادية (Will، Rose): يُسأل عنه اسماً، لا كلمةً («سوف»، «وردة»)."""
        return src in self.speakers and src.lower() in _WORD_NAMES

    def terms(self):
        """الأسماء بصيغة المسرد. ما هو كلمة عادية لا يُثبَّت داخل الجمل («Will you…»)."""
        return [(en, ar, True) for en, ar in list(self.names.items()) if en.lower() not in _WORD_NAMES]

    def fit(self, src, tr):
        return name_same_spelling(src, tr, {en: ar for en, ar, _cs in self.terms()})


def _speaker_label(s):
    """سطر فوق الحوار شكله اسم: كلمة إلى ثلاث، كل منها بحرف كبير، وليس وصفاً (Guard) ولا كلمة قرابة."""
    return (_name_ok(s) or s.lower() in _WORD_NAMES) and not is_kin(s) and not known_ui(s)


# ---------------- تحسين المحفوظ بخدمة اللاعب ----------------
def screen_ai_services(cfg, root=None):
    """خدمات تحسين ترجمة الشاشة بترتيبها، بالشروط نفسها التي للألعاب المعرّبة: اختار اللاعب خدمة ذكاء اصطناعي، والتحسين غير
    موقوف. النموذج الذي على جهازه لا يعمل واللعبة مفتوحة (يأخذ ذاكرتها)، ومن اختاره لا تُرسل نصوصه إلى الإنترنت."""
    if not fast_first_enabled(cfg) or not cfg.get("live_fast", True) or cfg.get("refine_hold") \
            or (root and not refine_enabled(root)):
        return []
    return [p for p in refine_services(cfg, cfg["provider"]) if p not in SLOW_PROVIDERS]


class ScreenRefiner:
    """الجملة تُعرض فوراً بترجمة سريعة، ثم تحسّنها خدمة اللاعب في الخلفية ومعها ما قيل قبلها. يشمل ما حُفظ من جلسات سابقة
    حين يظهر من جديد. ما لم يصل دوره يُكمل في الجلسة التالية. يعمل والترجمة تعمل فقط."""
    BATCH, WAIT, LIMIT, DONE = 8, 12.0, 400, 6000

    def __init__(self, key, make, services, better, path=None):
        """make(الخدمة) ← Translator، better(النص، الترجمة) من خيط خلفي."""
        self.path = path or os.path.join(SCREEN_DIR, "refine", key + ".json")
        self.make, self.services, self.better = make, list(services), better
        self.todo = {}   # النص ← [المشهد قبله، خدمات رفضته]
        self.done = {}   # ما انتهى أمره، حُسّن أو رُفض: لا يُرسل ثانية
        self.minor = {}  # جمل استثناء القاصرين: لا تصل خدمة أخرى، ولا في سياق غيرها
        self.trs = {}
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.wake = threading.Event()
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            self.todo = {k: [str(v[0]), [str(x) for x in v[1]]] for k, v in d["todo"].items()}
            self.done, self.minor = dict.fromkeys(d["done"]), dict.fromkeys(d["minor"])
        except Exception:  # noqa
            pass
        if self.services:
            threading.Thread(target=self._run, daemon=True).start()

    def add(self, src, scene):
        if len(src.split()) < 3 and not _CJK_RX.search(src):
            return  # كلمات القوائم: الترجمة السريعة تكفيها
        with self.lock:
            if src in self.todo or screen_norm(src) in self.done:
                return
            self.todo[src] = [scene, []]
            while len(self.todo) > self.LIMIT:
                self.todo.pop(next(iter(self.todo)))
        self.wake.set()

    def close(self):
        self.stop.set()
        self.wake.set()
        with self.lock:
            while len(self.done) > self.DONE:
                self.done.pop(next(iter(self.done)))
            if not self.todo and not self.done:
                return
            data = json.dumps({"todo": self.todo, "done": list(self.done), "minor": list(self.minor)}, ensure_ascii=False)
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            _write_text(self.path, data)
        except OSError:
            pass

    def _run(self):
        while not self.stop.is_set() and self.services:
            self.wake.wait()
            self.wake.clear()
            t_end = time.time() + self.WAIT  # دفعة من الحوار نفسه أفضل من جملة وحدها، وأقل طلبات
            while len(self.todo) < self.BATCH and time.time() < t_end and not self.stop.wait(0.2):
                pass
            while self.todo and self.services and not self.stop.is_set():
                try:
                    self._batch()
                except Exception as e:  # noqa — التحسين إضافة: الترجمة السريعة معروضة
                    screen_log("توقف تحسين الشاشة: %s" % e)
                    return

    def _end(self, src):
        self.todo.pop(src, None)
        self.done[screen_norm(src)] = None

    def _batch(self):
        def turn(v):
            return next((x for x in self.services if x not in v[1]), None)
        with self.lock:
            items = list(self.todo.items())
            p = turn(items[0][1])
            part = dict([(s, v) for s, v in items if turn(v) == p][:self.BATCH])
            if p is None:  # رفضتها كل الخدمات: تبقى الترجمة السريعة
                for s in part:
                    self._end(s)
                return
        scene = "\n".join(x for x in list(part.values())[-1][0].split("\n") if not any(m in screen_norm(x) for m in self.minor))
        try:
            if p not in self.trs:
                self.trs[p] = self.make(p)
            t = self.trs[p]
            t.scene, t.local_short, t.patient = scene, False, True
            res, errs = t.translate(list(part), stop=self.stop)
            halt = t.halt
        except Exception as e:  # noqa
            res, errs, halt = {}, [], str(e) or "other"
        if self.stop.is_set():
            return  # تُكمل في الجلسة التالية
        why = dict(errs)
        halt = halt or next((e for e in why.values() if e not in AI_REFUSALS and e != TOKEN_LOST), None)
        if halt:  # تعذرت (رصيد، مفتاح، انقطاع): لا تُجرَّب ثانية في هذه الجلسة
            screen_log("تحسين الشاشة: %s توقفت (%s)" % (p, str(halt)[:80]))
            self.services.remove(p)
        with self.lock:
            for s, v in part.items():
                e = why.get(s)
                if e == AI_MINOR:
                    self.minor[screen_norm(s)] = None
                if s not in res and e == AI_REFUSED and len(v[1]) < 2:  # للخدمة التالية (ثلاث على الأكثر)، آخر الصف
                    self.todo.pop(s, None)
                    self.todo[s] = [v[0], v[1] + [p]]
                elif s in res or e in (AI_REFUSED, AI_MINOR, TOKEN_LOST) or not halt:
                    self._end(s)
        n = 0
        for s in part:
            tr = (res.get(s) or "").strip()
            if has_arabic(tr):
                self.better(s, tr)
                n += 1
        if n:
            screen_log("تحسين الشاشة: %s حسّنت %d" % (p, n))
