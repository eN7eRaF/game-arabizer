# @arabizer-part indent=0
# نص يصعد من أسفل الشاشة (مقدمة القصة): العربية تصعد معه بسرعته.
#   المكان الذي تقيسه القراءة قديم دائماً (التصوير والقراءة يأخذان وقتاً)، فالعرض يحسب المكان الآن من السرعة.
#   كل فقرة لها مكان ثابت في «الورقة»، والذي يتحرك هو الورقة كلها، فلا يُرتَّب النص من جديد مع كل قراءة.


def _roll_long(s):
    """جملة من القصة، لا اسم أو وظيفة في قائمة فريق العمل (تبقى كما هي)."""
    s = (s or "").strip()
    n = len(s.split())
    if _CJK_RX.search(s):
        return len(s) >= 10 or s.endswith(("。", "！", "？"))
    return n >= 5 or n >= 2 and s.rstrip("\"'”’").endswith((".", "!", "?", "…", ","))


def _roll_join(paras):
    """أسطر متباعدة لجملة واحدة، كما تُكتب مقدمات القصص: يكملها سطر يبدأ بحرف صغير."""
    out = []
    for p in sorted(paras, key=lambda p: p["y"]):
        o = out[-1] if out else None
        if o and p["src"][:1].islower() and not _OPEN_STOP.search(o["src"]) and \
                -0.3 * p["lh"] < p["y"] - o["y"] - o["h"] < 2.2 * p["lh"] and min(p["lh"], o["lh"]) > 0.7 * max(p["lh"], o["lh"]) and (
                    abs(p["x"] - o["x"]) < 1.5 * p["lh"] or abs(p["x"] + p["w"] / 2.0 - o["x"] - o["w"] / 2.0) < 1.5 * p["lh"]):
            x, r = min(o["x"], p["x"]), max(o["x"] + o["w"], p["x"] + p["w"])
            mid = abs(p["x"] + p["w"] / 2.0 - o["x"] - o["w"] / 2.0) < 0.6 * p["lh"] < abs(p["x"] - o["x"])
            look = dict(o["look"], mid=mid or o["look"].get("mid")) if o.get("look") else o.get("look")
            out[-1] = dict(o, src=_join_text(o["src"], p["src"]), x=x, w=r - x, h=p["y"] + p["h"] - o["y"], n=o["n"] + p["n"], look=look)
        else:
            out.append(p)
    return out


_OPEN_STOP = re.compile(r"[.!?…:][\"'”’]*\s*$")


class ScreenRoll:
    """يتابع النص بين القراءات. feed يعيد "" (ثابت)، أو "moving" (يتحرك بلا سرعة معروفة: قائمة يمرّرها اللاعب، تختفي
    ترجمتها حتى تتوقف)، أو "roll" (يصعد بسرعة ثابتة: rows وat وspeed)."""
    LOST = 2

    def __init__(self):
        self.reset()

    def reset(self):
        self.prev, self.moves = None, []  # moves: [(السرعة، الإزاحة، ارتفاع السطر)] لحركات متتالية
        self.on = False
        self.rows, self.at, self.speed, self.t, self.miss = [], 0.0, 0.0, 0.0, 0

    @staticmethod
    def _shift(old, new):
        """كم صعد النص بين قراءتين (نقاط)، أو None إن لم يتفق نصان على مسافة واحدة."""
        got = []
        for a in old:
            ka = screen_fold(screen_norm(a["src"]))
            if len(ka) < 6:
                continue
            for b in new:
                kb = screen_fold(screen_norm(b["src"]))
                if len(kb) < 6 or abs(a["lh"] - b["lh"]) > 0.35 * a["lh"]:
                    continue
                if ka == kb or kb.startswith(ka) or ka.startswith(kb):  # السطر الأول نفسه
                    got.append((a["y"] - b["y"], a["lh"], len(kb)))
                elif ka.endswith(kb) or kb.endswith(ka):  # خرج أوله من أعلى الشاشة
                    got.append((a["y"] + a["h"] - b["y"] - b["h"], a["lh"], len(kb)))
        if not got:
            return None
        lh = sorted(g[1] for g in got)[len(got) // 2]
        best = max(([g for g in got if abs(g[0] - c[0]) < 0.4 * lh] for c in got), key=len)
        if len(best) * 2 <= len(got) or len(best) < 2 and best[0][2] < 16:
            return None
        ds = sorted(g[0] for g in best)
        return ds[len(ds) // 2], lh

    def feed(self, paras, t):
        paras = _roll_join(paras)
        if self.on:
            return self._go(paras, t)
        prev, self.prev = self.prev, (paras, t)
        got = self._shift(prev[0], paras) if prev and 0.05 < t - prev[1] < 4 else None
        if got and abs(got[0]) < 0.25 * got[1] and t - prev[1] < 1.5:
            self.prev = prev  # أقل من أن يُقاس: يُقارن بالقراءة الأقدم
            return ""
        if not got or abs(got[0]) < 0.25 * got[1]:
            self.moves = []
            return ""
        d, lh = got
        self.moves.append((d / (t - prev[1]), d, lh))
        if len(self.moves) < 2:
            return ""
        (u, _d, _l), (v, d, lh) = self.moves[-2:]
        if v <= 0 or abs(u - v) * (d / v) > max(0.35 * lh, 0.15 * d):
            return "moving"
        self.on, self.speed, self.at, self.t, self.miss, self.rows = True, (u + v) / 2.0, 0.0, t, 0, []
        self._merge(paras, t)
        return "roll"

    def _go(self, paras, t):
        dt = max(0.01, t - self.t)
        lh = sorted(r["lh"] for r in self.rows)[len(self.rows) // 2] if self.rows else 20.0
        want = self.speed * dt
        got = self._shift([dict(r, y=r["y"] - self.at) for r in self.rows], paras)
        if got and abs(got[0] - want) > max(1.0 * lh, 0.35 * want):  # توقف، أو قفز، أو أسرع اللاعب المقطع
            self.reset()
            self.prev = (paras, t)
            return "" if abs(got[0]) < 0.25 * lh else "moving"
        self.miss = 0 if got else self.miss + 1
        if self.miss > self.LOST:
            self.reset()
            self.prev = (paras, t)
            return ""
        d = got[0] if got else want
        self.at += d
        self.t = t
        if got:  # خطأ القراءة نقطة أو نقطتان، فالسرعة متوسط لا آخر قياس
            self.speed += (d / dt - self.speed) * min(0.4, 0.3 * dt)
        self._merge(paras, t)
        return "roll"

    def _merge(self, paras, t):
        low = max((p["y"] + p["h"] for p in paras), default=0)
        hit = []
        for p in paras:
            k = screen_fold(screen_norm(p["src"]))
            p = dict(p, y=p["y"] + self.at)
            r = next((r for r in self.rows if not any(r is x for x in hit) and p["y"] < r["y"] + r["h"] + 0.2 * p["lh"]
                      and r["y"] < p["y"] + p["h"] + 0.2 * p["lh"] and self._same(r["key"], k)), None)
            if r is None:
                r = dict(p, key=k, grew=self.at, lost=0, ready=False)
                self.rows.append(r)
            elif len(k) > len(r["key"]) + 1 and not r["ready"]:  # دخل سطر آخر منها من أسفل الشاشة
                r.update(p, key=k, grew=self.at)
            hit.append(r)
            r["lost"] = 0
            # اكتملت: تحتها نص آخر، أو صعدت أكثر من سطر ولم يتبعها شيء
            r["ready"] = r["ready"] or p["y"] - self.at + p["h"] < low - 0.5 * p["lh"] or self.at - r["grew"] > 2.4 * p["lh"]
        for r in self.rows:
            if not any(r is x for x in hit):
                r["lost"] += 1
        self.rows = [r for r in self.rows if r["lost"] < self.LOST and r["y"] + r["h"] > self.at]

    @staticmethod
    def _same(a, b):
        import difflib
        if a == b or a.startswith(b) or b.startswith(a) or a.endswith(b) or b.endswith(a):
            return True
        n = min(len(a), len(b))
        return n >= 8 and max(difflib.SequenceMatcher(None, a[:n], b[:n]).ratio(), difflib.SequenceMatcher(None, a[-n:], b[-n:]).ratio()) >= 0.85

    def view(self):
        """الفقرات بأماكنها في الورقة (المعروض منها ما صعد عنه at)."""
        return [dict({k: v for k, v in r.items() if k not in ("key", "grew", "lost", "ready")},
                     held=not r["ready"] or not _roll_long(r["src"]), say=None) for r in self.rows]

    def wanted(self):
        return [r["src"] for r in self.rows if r["ready"] and _roll_long(r["src"])]
