# @arabizer-part indent=0
# ترجمة نصوص الشاشة: الترجمة هنا سباق مع اللاعب، فلا تنتظر جملة خدمة لا ترد. مشتركة بين كل الأنظمة.
#   نصوص اللقطة الواحدة في طلب واحد، وكل لقطة في طلبها: طلب معلّق لا يوقف ما بعده.
#   لم يصل الرد خلال مهلة قصيرة ← تُطلب من خدمة أخرى، ويفوز أول رد. والخدمة التي علِقت تُؤخَّر دقيقة.


def known_field(text):
    """«Price: 50» و«Type: One-Handed»: الاسم والقيمة كلاهما معروف، فلا يُترجم الحقل كجملة. وإلا None."""
    name, sep, val = text.partition(":")
    a, val = known_ui(name.strip()), val.strip()
    if not sep or not a or not val:
        return None
    b = val if not re.search(r"[^\W\d_]", val) else known_ui(val) or known_item(val, True)
    return "%s: %s" % (a, b) if b else None


# عتاد الألعاب: المترجم الآلي يأخذ المادة اسماً (Plate Helm «خوذة اللوحة»)، وهي صفة تتبع القطعة في التذكير والتأنيث
_GEAR = {"helm": "خوذة", "helmet": "خوذة", "cap": "قبعة", "hood": "قلنسوة", "armor": "درع", "armour": "درع", "shield": "ترس",
         "sword": "سيف", "dagger": "خنجر", "axe": "فأس", "mace": "هراوة", "bow": "قوس", "spear": "رمح", "staff": "عصا",
         "ring": "خاتم", "boots": "حذاء", "gloves": "قفازات", "gauntlets": "قفازات", "belt": "حزام", "robe": "رداء",
         "vest": "سترة", "cloak": "عباءة"}
_GEAR_SHE = ("فأس", "عصا", "قفازات", "دروع")  # مؤنثة بلا تاء
_MADE_OF = {"plate": "صفائحي", "chain": "زردي", "leather": "جلدي", "iron": "حديدي", "steel": "فولاذي", "silver": "فضي",
            "golden": "ذهبي", "bronze": "برونزي", "wooden": "خشبي", "cloth": "قماشي", "padded": "مبطّن", "light": "خفيف",
            "medium": "متوسط", "heavy": "ثقيل", "short": "قصير", "long": "طويل"}


def known_item(text, kind=False):
    """«Chain Helm» ← «خوذة زردية». kind: فئة لا قطعة («Heavy armor» ← «دروع ثقيلة»). أو None."""
    made, _sp, gear = text.strip().rstrip(".").lower().partition(" ")
    a, b = _GEAR.get(gear), _MADE_OF.get(made)
    if not a or not b:
        return None
    a = "دروع" if kind and a == "درع" else a
    return "%s %s%s" % (a, b, "ة" if a.endswith("ة") or a in _GEAR_SHE else "")


class ScreenTranslator:
    REST = 60  # ثوانٍ تُجرَّب فيها الخدمة التي لم ترد بعد غيرها لا قبله

    def __init__(self, live, patience=4.0, make=None, scene=None):
        """make() ← مترجم اللعبة (مسردها وبطاقتها)، وscene() ← ما قيل قبل النص."""
        self.live = live
        self.make = make or live.get_translator
        self.scene = scene or (lambda: "")
        self.patience = patience
        self.q = queue.Queue()
        self.bad = {}  # الخدمة ← حتى متى تُؤخَّر
        self.open = True
        threading.Thread(target=self._collect, daemon=True).start()

    def close(self):
        self.open = False
        self.q.put(None)

    def submit(self, text, done, wanted=None):
        """done(الترجمة، الخطأ) من خيط خلفي. wanted: هل ما زال النص على الشاشة؟ (لا ← done(None, "") بلا طلب)."""
        self.q.put((text, done, wanted))

    def _collect(self):
        while self.open:
            it = self.q.get()
            batch, size, t_end = [], 0, time.time() + 0.15
            while it:
                batch.append(it)
                size += len(it[0])
                if len(batch) >= 25 or size > 1500:
                    break
                try:
                    it = self.q.get(timeout=max(0.0, min(0.03, t_end - time.time())))
                except queue.Empty:
                    break
            if batch:
                threading.Thread(target=self._batch, args=(batch,), daemon=True).start()

    def _batch(self, batch):
        want = {}
        try:
            self.live.reload()
        except Exception:  # noqa — الذاكرة المشتركة تحسين: الترجمة تكمل بدونها
            pass
        for text, done, wanted in batch:
            if wanted and not wanted():
                self._tell(done, None, "")
                continue
            try:
                if looks_like_name(text):
                    learn_name(text.strip())  # الاسم وحده على الشاشة (اسم المتكلم) يثبت كتابته داخل الجمل
                tr = known_field(text) or known_item(text) or self.live.peek(text, "none")
            except Exception:  # noqa
                tr = None
            if tr:
                self._tell(done, tr, None)
            else:
                want.setdefault(text, []).append(done)
        if not want:
            return
        try:
            left, why = self._race(want)
        except Exception as e:  # noqa
            left, why = want, str(e)
        for text, dones in left.items():
            screen_log("لم تُترجم (%s): %s" % (why, text[:60]))
            for done in dones:
                self._tell(done, None, why)

    @staticmethod
    def _tell(done, tr, err):
        try:
            done(tr, err)
        except Exception as e:  # noqa — النافذة أُغلقت أثناء الترجمة
            screen_log("تعذر تسليم الترجمة: %s" % e)

    def services(self, first):
        """الخدمات بترتيب تجربتها. النموذج الذي على الجهاز وحده: من اختاره لا تُرسل نصوصه إلى الإنترنت."""
        out = [first]
        if first.provider not in SLOW_PROVIDERS:
            for p in ("google", "ms_free"):
                if p != first.provider:
                    alt = Translator(p, source_lang=first.source_lang, glossary=list(first.glossary), expand=first.expand)
                    alt.exact = first.exact
                    out.append(alt)
        now = time.time()
        return sorted(out, key=lambda t: self.bad.get(t.provider, 0) > now)

    def _wait(self, tr):
        """كم ننتظر الخدمة قبل طلب غيرها."""
        if tr.provider in SLOW_PROVIDERS:
            return self.patience * 15
        return self.patience * (3 if is_ai_provider(tr.provider) else 1)

    def _race(self, want):
        """يترجم نصوص want ويسلّم كل نص حين يصل. يعيد ما لم يصل وسبب ذلك."""
        cond = threading.Condition()
        why = {}  # الخدمة ← سبب الفشل ("" = انتهت بلا خطأ)

        def call(tr, texts):
            err = ""
            try:
                res, errs = tr.translate(texts)
                if errs and not res:
                    err = str(errs[0][1])
            except Exception as e:  # noqa
                res, err = {}, str(e) or type(e).__name__
            res = {k: v for k, v in res.items() if v}
            if res:
                self.bad.pop(tr.provider, None)
                self.live.remember(res)
            elif err and err != TOKEN_LOST:
                self.bad[tr.provider] = time.time() + self.REST
            with cond:
                got = [(t, want.pop(t)) for t in texts if t in res and t in want]
                why[tr.provider] = err
                cond.notify_all()
            for t, dones in got:
                for done in dones:
                    self._tell(done, self.live._finish(t, res[t], "none", None), None)

        order = self.services(self.make())
        for n, tr in enumerate(order):
            wait = self._wait(tr)
            tr.scene = self.scene()
            tr.local_short = False  # النموذج المحلي يأخذ ذاكرة اللعبة
            tr.quick = wait + 2  # رد متأخر قليلاً ما زال ينفع إن تأخرت الثانية أيضاً
            with cond:
                texts = list(want)
            threading.Thread(target=call, args=(tr, texts), daemon=True).start()
            with cond:
                cond.wait_for(lambda: not want or tr.provider in why, wait)
                if not want:
                    return {}, ""
                if tr.provider not in why:
                    self.bad[tr.provider] = time.time() + self.REST
                    screen_log("%s لم ترد خلال %.0fث%s" % (tr.provider, wait, " — نكمل بخدمة أخرى"
                                                           if n + 1 < len(order) else ""))
        with cond:  # المهلة الأخيرة لما تأخر
            cond.wait_for(lambda: not want or len(why) == len(order), 2)
            left = dict(want)
            want.clear()  # رد يصل بعد هذا يُحفظ للمرة القادمة ولا يُسلَّم مرتين
            return left, " | ".join("%s: %s" % (t.provider, why.get(t.provider, "timed out") or "بلا ترجمة") for t in order)
