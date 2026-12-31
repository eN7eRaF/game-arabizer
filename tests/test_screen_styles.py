"""ترجمة الشاشة على مئات الشاشات المرسومة بأشكال مختلفة (أزرار ولوحات وحوار وقوائم، بألوان وخطوط وظلال وإطارات
ومقاسات متنوعة، ومربعات قراءة غير دقيقة): إصلاح للعبة لا يُقبل إن أفسد غيرها. كل شاشة من بذرتها، فتُعاد كما هي.
  python tests/test_screen_styles.py [من-إلى] [مجلد مشروع آخر للمقارنة] [مجلد لحفظ صور ما فشل]"""
import os
import random
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.name == "nt":  # offscreen على ويندوز بلا خطوط: كل حرف مربع فارغ
    os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402

Qt = QtCore.Qt
WORDS = "guard castle sword night river leave before dawn king promise follow stranger village silver door never road".split()
SHORT = ["New Game", "Options", "Strength", "Skill", "Will", "Quit", "Load", "Magic", "Yes", "Agility", "Extras"]
NAMES = ["Elenor", "Captain Rhys", "Old Man", "Mira", "Jun"]
# (لون اللوحة، ألوان نص تناسبها)
PANELS = [((58, 53, 50), [(255, 255, 255), (190, 155, 125), (240, 210, 120)]), ((70, 70, 70), [(240, 240, 240), (51, 119, 51), (230, 120, 110)]),
          ((18, 24, 60), [(255, 255, 255), (150, 200, 255), (255, 220, 90)]), ((0, 0, 0), [(255, 255, 255), (220, 60, 50)]),
          ((232, 215, 178), [(60, 35, 15), (130, 20, 20), (20, 60, 110)]), ((245, 245, 245), [(20, 20, 20), (0, 90, 200)]),
          ((110, 30, 35), [(255, 240, 220), (255, 205, 80)]), ((40, 95, 80), [(255, 255, 255), (250, 230, 150)]),
          ((150, 170, 190), [(15, 20, 30), (255, 255, 255)])]
FONTS = [("DejaVu Sans", "Verdana", "Segoe UI"), ("DejaVu Serif", "Georgia", "Cambria"), ("Liberation Serif", "Times New Roman"),
         ("Liberation Sans", "Arial")]  # أول الموجود في كل نظام
FRAMES = [(235, 200, 90), (255, 255, 255), (20, 20, 20), (140, 90, 40), (120, 180, 230)]
AR = {"short": ["القوة", "الخيارات", "خروج", "لعبة جديدة"], "long": ["أقنعته بعدم الهروب.", "أبلغت الحراس عنه قبل الفجر.", "رفضت، لكنني ساعدته على الخروج."],
      "name": ["إلينور"]}


def load(root):
    """(الوحدة، ScreenOverlay، ScreenSession) من مشروع: الواجهة من src مباشرة."""
    import harness as H
    H.fresh_home()
    app = H.load_app(os.path.join(root, "arabizer.py"))
    ns = dict(vars(app))
    ns.update(QtCore=QtCore, QtGui=QtGui, QtWidgets=QtWidgets, Qt=Qt, cfg={}, colors={}, __name__="styles")
    with open(os.path.join(root, "src", "ui", "screen_overlay.py"), encoding="utf-8") as f:
        exec(compile(f.read(), "screen_overlay.py", "exec"), ns)
    return app, ns["ScreenOverlay"], ns["ScreenSession"]


def dist(a, b):
    return max(abs(x - y) for x, y in zip(a, b))


class Scene(object):
    """شاشة واحدة: clean بلا نص، وshot بالنص، وtexts ما فيها: {text, box المربع الصحيح، read مربع القارئ، kind، fill، group}."""

    KINDS = ("buttons", "buttons", "labels", "dialogue", "dialogue", "menu")

    def __init__(self, seed):
        self.seed = seed
        self.r = r = random.Random(seed)
        self.u = r.choice((0.7, 1.0, 1.4, 2.0))  # مقاس الشاشة
        self.w, self.h = int(1280 * self.u), int(720 * self.u)
        self.clean = QtGui.QImage(self.w, self.h, QtGui.QImage.Format.Format_RGB32)
        self.kind = r.choice(self.KINDS)
        self.panel, fills = r.choice(PANELS)
        self.fill = r.choice(fills)
        self.effect = r.choice(("plain", "shadow", "soft", "outline"))
        have = QtGui.QFontDatabase.families()
        names = r.choice(FONTS)
        self.font = QtGui.QFont(next((f for f in names if f in have), names[0]))
        self.font.setBold(r.random() < 0.5)
        self.size = int(r.uniform(20, 34) * self.u)
        self.font.setPixelSize(self.size)
        self.fm = QtGui.QFontMetricsF(self.font)
        self.tall = r.choice((1.0, 1.0, 1.15, 1.35, 1.6))  # كم يبالغ القارئ في ارتفاع بعض المربعات
        self.texts, self.boxes = [], []
        p = QtGui.QPainter(self.clean)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        self.backdrop(p)
        getattr(self, "draw_" + self.kind)(p)
        p.end()
        self.fringe = random.Random(seed * 7 + 1).random() < 0.3  # حروف ويندوز (ClearType): حوافها ملوّنة
        if not self.fringe:
            self.shot = self.typed(0)
            return
        self.shot = QtGui.QImage(self.clean.size(), self.clean.format())
        self.shot.fill(0)
        for dx, c in ((1 / 3.0, (255, 0, 0)), (0, (0, 255, 0)), (-1 / 3.0, (0, 0, 255))):
            one = self.typed(dx)
            p = QtGui.QPainter(one)
            p.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_Multiply)
            p.fillRect(one.rect(), QtGui.QColor(*c))
            p.end()
            p = QtGui.QPainter(self.shot)
            p.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_Plus)
            p.drawImage(0, 0, one)
            p.end()

    def typed(self, dx):
        """الشاشة ونصوصها مزاحة dx من البكسل."""
        img = self.clean.copy()
        p = QtGui.QPainter(img)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.translate(dx, 0)
        for t in self.texts:
            self.write(p, t)
        p.end()
        return img

    def backdrop(self, p):
        """خلفية المشهد وراء اللوحات: أشكال كثيرة الألوان."""
        r = self.r
        c = lambda: QtGui.QColor(r.randrange(40, 230), r.randrange(40, 230), r.randrange(40, 230))  # noqa: E731
        g = QtGui.QLinearGradient(0, 0, 0, self.h)
        g.setColorAt(0, c())
        g.setColorAt(1, c())
        p.fillRect(0, 0, self.w, self.h, g)
        p.setPen(Qt.PenStyle.NoPen)
        for _k in range(26):
            p.setBrush(c())
            x, y, a, b = r.randrange(self.w), r.randrange(self.h), r.randrange(20, 260), r.randrange(20, 200)
            (p.drawEllipse if r.random() < 0.5 else p.drawRect)(x, y, int(a * self.u), int(b * self.u))

    def box(self, p, x, y, w, h):
        """لوحة أو زر: لون أو تدرّج ناعم، وإطار، وتظليل خفيف عند الحافة أحياناً."""
        fr, q = self.frame, QtCore.QRectF(x, y, w, h)
        self.boxes.append(QtCore.QRectF(q))

        def shape(a):  # حافة مستقيمة أو مدوّرة، أو زوايا مشطوفة تدخل نحو النص
            c = fr["cut"]
            if not c:
                return p.drawRoundedRect(a, fr["round"], fr["round"])
            x0, y0, x1, y1 = a.left(), a.top(), a.right(), a.bottom()
            p.drawPolygon(QtGui.QPolygonF([QtCore.QPointF(*v) for v in (
                (x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c))]))
        p.setBrush(QtGui.QColor(*fr["color"]))
        p.setPen(Qt.PenStyle.NoPen)
        shape(q)
        q = q.adjusted(fr["w"], fr["w"], -fr["w"], -fr["w"])
        g = QtGui.QLinearGradient(0, q.top(), 0, q.bottom())
        dark = lambda k: QtGui.QColor(*(int(v * k) for v in self.panel))  # noqa: E731
        if fr["shade"]:
            for at, k in ((0, 0.55), (0.14, 1), (0.86, 1), (1, 0.55)):
                g.setColorAt(at, dark(k))
        else:
            g.setColorAt(0, dark(1))
            g.setColorAt(1, dark(0.86 if fr["grad"] else 1))
        p.setBrush(g)
        shape(q)

    def new_frame(self):
        r = self.r
        self.frame = {"color": r.choice([f for f in FRAMES if dist(f, self.panel) > 60]), "w": max(1, int(r.uniform(1.5, 6) * self.u)),
                      "round": r.choice((0, 0, 8, 16)) * self.u, "shade": r.random() < 0.4, "grad": r.random() < 0.5}
        k = random.Random(self.seed * 7 + 2)
        self.frame["cut"] = self.size * k.uniform(0.3, 0.6) if k.random() < 0.3 else 0
        self.side = k.uniform(0.3, 0.6)  # بُعد نص اللافتة عن حافتها: قد يبدأ عند زاويتها

    def add(self, text, x, y, kind, group, fill=None):
        """سطر نص أعلى حروفه y: مربعه الصحيح، ومربع القارئ وفيه خطأ."""
        r, ink = self.r, self.fm.tightBoundingRect(text)
        m = 0.12 * ink.height()
        b = QtCore.QRectF(x, y - m, ink.width(), ink.height() + 2 * m)
        k = r.uniform(1.0, self.tall) if r.random() < 0.6 else 1.0
        extra, up = b.height() * (k - 1), r.uniform(0.3, 0.7)
        k = random.Random(self.seed * 7 + len(self.texts) + 3)
        if extra <= 0 and k.random() < 0.3:  # ومربع أقصر من حروفه قليلاً
            extra = -k.uniform(0, 0.16) * b.height()
        q = b.adjusted(-r.uniform(0, 0.2) * m, -extra * up, r.uniform(0, 0.4) * m, extra * (1 - up))
        self.texts.append({"text": text, "at": QtCore.QPointF(x - ink.x(), y - ink.y()), "box": b, "read": q, "kind": kind,
                           "fill": fill or self.fill, "group": group})
        return b

    def write(self, p, t):
        n, back = max(1, int(self.size * 0.06)), self.panel
        near = tuple(int(v * 0.5) for v in back)
        up = sum(t["fill"]) > sum(back)
        edge = (0, 0, 0) if up else (255, 255, 255)
        if self.effect == "outline" and self.kind != "menu" and not up:
            edge = near  # حروف داكنة فوق لوحة فاتحة: حدها قلما يكون أبيض
        spots = {"plain": [], "shadow": [(n, n)], "soft": [(n, n), (n + 1, n + 1)],
                 "outline": [(a, b) for a in range(-n, n + 1) for b in range(-n, n + 1) if a or b]}[self.effect]
        path = QtGui.QPainterPath()
        path.addText(t["at"], self.font, t["text"])
        for a, b in spots if up or self.effect == "outline" else []:
            p.fillPath(path.translated(a, b), QtGui.QColor(*(near if self.effect == "soft" else edge)))
        p.fillPath(path, QtGui.QColor(*t["fill"]))

    def sentence(self, a, b):
        ws = [self.r.choice(WORDS) for _k in range(self.r.randint(a, b))]
        return " ".join(ws).capitalize() + self.r.choice((".", ".", "!", "?"))

    def draw_buttons(self, p):
        r = self.r
        self.new_frame()
        n, mid = r.randint(2, 4), r.random() < 0.6
        ts = [self.sentence(3, 6) if r.random() < 0.75 else r.choice(SHORT) for _k in range(n)]
        lh = self.size * 1.0
        h = lh * r.uniform(1.2, 2.3) + 2 * self.frame["w"]
        gap = r.uniform(0.15, 0.9) * lh
        w = max(self.fm.horizontalAdvance(t) for t in ts) * r.uniform(1.25, 1.7) + 2 * lh
        x, y = r.uniform(0.05, 0.3) * self.w, r.uniform(0.08, 0.2) * self.h
        w = min(w, self.w - x - 5)
        for i, t in enumerate(ts):
            self.box(p, x, y, w, h)
            ink = self.fm.tightBoundingRect(t)
            self.add(t, x + (w - ink.width()) / 2.0 if mid else x + self.frame["w"] + 0.8 * lh, y + (h - ink.height()) / 2.0, "button", i)
            y += h + gap

    def draw_labels(self, p):
        r = self.r
        self.new_frame()
        lh = self.size * 1.0
        ts = r.sample(SHORT, r.randint(2, 4))
        w = max(self.fm.horizontalAdvance(t) for t in ts) * 1.5 + 2 * lh
        h = lh * r.uniform(1.15, 2.0) + 2 * self.frame["w"]  # ومنها ما يكاد نصه يلامس إطاره
        x, y = r.uniform(0.02, 0.5) * self.w, r.uniform(0.05, 0.3) * self.h
        for i, t in enumerate(ts):
            self.box(p, x, y, w, h)
            ink = self.fm.tightBoundingRect(t)
            self.add(t, x + self.frame["w"] + self.side * lh, y + (h - ink.height()) / 2.0, "label", i)
            y += h + r.uniform(0.2, 0.6) * lh

    def draw_dialogue(self, p):
        r = self.r
        self.new_frame()
        lh = self.size * 1.0
        n, name = r.randint(1, 3), r.random() < 0.7
        ts = [self.sentence(4, 7) for _k in range(n)]
        pitch = lh * r.uniform(1.35, 1.75)
        x, w = 0.06 * self.w, 0.88 * self.w
        h = pitch * (n + name) + 1.6 * lh + 2 * self.frame["w"]
        y = self.h - h - 0.03 * self.h
        self.box(p, x, y, w, h)
        x, y = x + self.frame["w"] + 1.2 * lh, y + self.frame["w"] + 0.8 * lh
        if name:
            fills = [f for q, fs in PANELS if q == self.panel for f in fs if f != self.fill]
            self.add(r.choice(NAMES), x, y, "name", 0, r.choice(fills))
            y += pitch
        for t in ts:
            self.add(t, x, y, "line", 0)
            y += pitch

    def draw_menu(self, p):
        """قائمة فوق سماء بتدرّج ناعم، بلا لوحة."""
        r = self.r
        g = QtGui.QLinearGradient(0, 0, 0, self.h)
        g.setColorAt(0, QtGui.QColor(*self.panel))
        g.setColorAt(1, QtGui.QColor(*(min(255, int(v * 0.75 + 12)) for v in self.panel)))
        p.fillRect(0, 0, self.w, self.h, g)
        x, y = r.uniform(0.1, 0.6) * self.w, r.uniform(0.15, 0.3) * self.h
        for i, t in enumerate(r.sample(SHORT, r.randint(3, 5))):
            self.add(t, x, y, "item", i)
            y += self.size * self.r.choice((1.7, 1.7, 1.7)) + 0


class Shop(Scene):
    """بطاقة سلعة في متجر: صفوف فيها حقول متجاورة («الكمية: 2 السعر: 13») يقرؤها القارئ سطراً واحداً، والاسم بلون والقيمة
    بلون، ونص باهت خلف النافذة يلتصق بآخر الصف. rows: [(سطر القارئ، [(الحقل، يساره، يمينه، لون الاسم، لون القيمة)])]."""
    KINDS = ("shop",)
    FIELDS = [("Quantity", "2 5 12"), ("Price", "13 50 1200"), ("Discount", "3 10"), ("Level", "4 17"), ("Damage", "25 7-12"),
              ("Category", "Light edged weapon|Heavy armor|Potion"), ("Type", "One Handed|Ring"), ("Damage type", "Normal|Fire")]

    def draw_shop(self, p):
        r = self.r
        self.new_frame()
        self.frame.update(cut=0, shade=False)
        self.rows, lh = [], self.size * 1.0
        fills = next(fs for q, fs in PANELS if q == self.panel)
        self.fill = max(fills, key=lambda c: dist(c, self.panel))
        value = r.choice([f for f in fills if dist(f, self.fill) > 70 and dist(f, self.panel) > 0.5 * dist(self.fill, self.panel)
                          and (sum(f) > sum(self.panel)) == (sum(self.fill) > sum(self.panel))] or [self.fill])
        x0, y, n = 0.05 * self.w, 0.08 * self.h, r.randint(2, 4)
        self.box(p, x0 - lh, y - lh, 0.92 * self.w, n * 1.6 * lh + 3 * lh)
        space, colon = self.fm.horizontalAdvance(" "), r.random() < 0.8
        dim = QtGui.QColor(*(int(b + 0.3 * (f - b)) for b, f in zip(self.panel, self.fill)))
        for k in range(n):
            x, parts, text = x0, [], ""
            for name, vals in r.sample(self.FIELDS[:5] if k == 0 else self.FIELDS, r.randint(2, 3) if k == 0 else r.randint(1, 2)):
                val = r.choice(vals.split("|") if "|" in vals else vals.split(" "))
                a = x
                for i, (s, c) in enumerate(((name + ":", self.fill), (val, value))):
                    self.texts.append({"text": s, "at": QtCore.QPointF(x, y + self.fm.ascent()), "fill": c, "group": k, "kind": "field"})
                    end = x + self.fm.horizontalAdvance(s)
                    x = end + space
                parts.append(("%s: %s" % (name, val), a, end, self.fill, value))
                text += (" " if text else "") + (name + (":" if colon or text or not val.isdigit() else "") + " " + val)
                x += r.choice((0, 0.3, 1.0)) * lh
            if r.random() < 0.5 and text[-1].isdigit():  # بقية جملة باهتة من خلف النافذة
                tail = r.choice(("medium", "/medium"))
                p.setPen(dim)
                p.setFont(self.font)
                p.drawText(QtCore.QPointF(end + 0.08 * lh, y + self.fm.ascent() + 0.1 * lh), tail)
                p.setPen(Qt.PenStyle.NoPen)
                end += 0.08 * lh + self.fm.horizontalAdvance(tail)
                text += tail
            up = 0.12 * lh
            self.rows.append(({"text": text, "x": x0 - r.uniform(0, 0.1) * lh, "y": y + self.fm.descent() * 0.5 - up * r.random(), "w": end - x0 + 0.1 * lh,
                               "h": self.fm.ascent() + self.fm.descent() * 0.6 + up * r.random()}, parts))
            y += 1.6 * lh
        if r.random() < 0.5:  # زر خلف النافذة تحت آخر حقل، قُرئ بلا أول حروفه
            p.setPen(dim)
            p.setFont(self.font)
            p.drawText(QtCore.QPointF(x0 + 0.5 * lh, y - 0.2 * lh + self.fm.ascent()), "Open Inventory")
            p.setPen(Qt.PenStyle.NoPen)
            a = self.fm.horizontalAdvance("O")
            self.rows.append(({"text": "pen Inventory", "x": x0 + 0.5 * lh + a, "y": y - 0.2 * lh + self.fm.descent() * 0.5,
                               "w": self.fm.horizontalAdvance("pen Inventory"), "h": self.fm.ascent() + self.fm.descent() * 0.6}, []))


def run_shop(root, seeds, keep=None):
    """{field: بذور لم تُفصل حقولها في أماكنها، ink: لون الاسم أو قيمته}."""
    app, _o, Session = load(root)
    me = type("M", (), {"_pixels": staticmethod(Session._pixels), "_room": staticmethod(Session._room)})()
    bad, total = {}, 0
    for seed in seeds:
        s, errs = Shop(seed), set()
        got = app.merge_lines([dict(ln) for ln, _p in s.rows], lambda ln, *above: Session._cut(me, s.shot, ln, *above))
        want = [(ln, f) for ln, parts in s.rows for f in parts]
        total += len(want)
        if len(got) != len(want):
            errs.add("field")
        for ln, (text, a, b, name, val) in want:
            q = next((q for q in got if q["text"].replace(":", "") == text.replace(":", "") and abs(q["y"] - ln["y"]) < ln["h"]), None)
            if q is None or q["x"] > a + 0.12 * ln["h"] or not b - 0.12 * ln["h"] <= q["x"] + q["w"] <= b + 1.2 * ln["h"]:
                errs.add("field")
                if keep:
                    print(seed, text, "المتوقع %d-%d" % (a, b), q and "القطعة %d-%d ارتفاع %d" % (q["x"], q["x"] + q["w"], q["h"]))
                continue
            k = Session._look(me, s.shot, Session._trim(me, s.shot, q), 1, 1)
            if not k or ":" in q["text"] and dist(k["fg"], name) > 70 or ":" in q["text"] and dist(k.get("val") or k["fg"], val) > 70:
                errs.add("ink")
                if keep:
                    print(seed, text, "اللون", name, val, k and (k["fg"], k.get("val"), k["base"], k["rim"]), s.effect, s.panel)
        for e in errs:
            bad.setdefault(e, []).append(seed)
        if errs and keep:
            s.shot.save(os.path.join(keep, "%s-shop-%d.png" % ("-".join(sorted(errs)), seed)))
    return bad, total


def run(root, seeds, keep=None):
    """{نوع الخطأ: [البذور]} وعدد النصوص."""
    app, Overlay, Session = load(root)
    me = type("M", (), {"_pixels": staticmethod(Session._pixels), "_room": staticmethod(Session._room)})()
    bad, total = {}, 0
    for seed in seeds:
        s = Scene(seed)
        items, k = [], 1.0 / s.u
        for t in s.texts:
            b = t["read"]
            q = {"text": t["text"], "x": b.x(), "y": b.y(), "w": b.width(), "h": b.height(), "lh": b.height(), "n": 1}
            if hasattr(Session, "_trim"):
                q = Session._trim(me, s.shot, q)
            q["look"] = Session._look(me, s.shot, q, 1, 1)
            t["now"] = q
        paras = [t["now"] for t in s.texts]
        app.clamp_rooms(paras)
        if hasattr(app, "agree_inks"):
            app.agree_inks(paras)
        for t in s.texts:
            q = t["now"]
            if q["look"]:
                q["look"]["room"] = [v * k for v in q["look"]["room"]]
            ar = s.r.choice(AR["name" if t["kind"] == "name" else "long" if len(t["text"].split()) > 2 else "short"])
            items.append((q["x"] * k, q["y"] * k, q["w"] * k, q["h"] * k, q["lh"] * k, 1, ar, q["look"]))
        o = Overlay()
        o.resize(1280, 720)
        o.set_items(items)
        total += len(items)
        errs = check(app, s, items, o, k)
        for e in errs:
            bad.setdefault(e, []).append(seed)
        if errs and keep:
            r = s.shot.scaled(1280, 720, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            r = r.convertToFormat(QtGui.QImage.Format.Format_ARGB32)
            p = QtGui.QPainter(r)
            o.render(p, QtCore.QPoint(), QtGui.QRegion(), QtWidgets.QWidget.RenderFlag.DrawChildren)
            p.end()
            r.save(os.path.join(keep, "%s-%d.png" % ("-".join(sorted(errs)), seed)))
        o.deleteLater()
    return bad, total


def check(app, s, items, o, k):
    """أخطاء هذه الشاشة: merged زران في نص واحد، split حوار انقسم، box صندوق فوق لوحة هادئة، color لون النص، stain أثر المحو، frame محو جزء من إطار الزر."""
    errs = set()
    for kind, g in app.screen_groups(items):
        if kind == "talk" and len({s.texts[i]["group"] for i in g}) > 1:
            errs.add("merged")
    if s.kind == "dialogue":
        if not any(kind == "talk" and len(g) == len(items) for kind, g in app.screen_groups(items)) and len(items) > 1:
            errs.add("split")
    if any(it["mode"] != "erase" for it in o.items):
        errs.add("box")
    for t in s.texts:
        look = t["now"]["look"]
        if look and app.contrast(t["fill"], s.panel) >= 2.2 and dist(look["fg"], t["fill"]) > 70:
            errs.add("color")
    if "box" not in errs:
        back = s.clean.scaled(1280, 720, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        r = s.shot.scaled(1280, 720, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        p = QtGui.QPainter(r)
        for it in o.items:
            p.drawImage(it["rect"], it["patch"])
        p.end()
        for it in o.items if s.boxes else ():  # بكسلات إطار الزر التي غطاها المحو
            q, lost = it["rect"].toAlignedRect().adjusted(-1, -1, 1, 1).intersected(r.rect()), 0
            for y in range(q.top(), q.bottom() + 1):
                for x in range(q.left(), q.right() + 1):
                    if dist(QtGui.QColor(back.pixel(x, y)).getRgb()[:3], s.frame["color"]) < 25:
                        lost += dist(QtGui.QColor(r.pixel(x, y)).getRgb()[:3], s.frame["color"]) > 50
            if lost > 8:
                errs.add("frame")
        for t in s.texts:  # ما بقي مكان النص بعد المحو مقابل اللوحة بلا نص
            b = t["box"]
            q = QtCore.QRectF(b.x() * k, b.y() * k, b.width() * k, b.height() * k).toAlignedRect().adjusted(-1, -1, 1, 1)
            d = []
            for y in range(max(0, q.top()), min(720, q.bottom()), 2):
                for x in range(max(0, q.left()), min(1280, q.right()), 3):
                    d.append(dist(QtGui.QColor(r.pixel(x, y)).getRgb()[:3], QtGui.QColor(back.pixel(x, y)).getRgb()[:3]))
            d.sort()
            if d and d[int(len(d) * 0.93)] > 26:
                errs.add("stain")
    return errs


LIMITS = {"merged": 0.5, "split": 0.5, "box": 2.0, "color": 2.0, "stain": 2.0, "frame": 2.0, "field": 2.0, "ink": 6.0}  # نسبة الشاشات المسموح أن تفشل: تُخفَّض ولا تُرفع


def main(argv):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    QtWidgets.QApplication.instance().setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    a, _sep, b = (argv[0] if argv else "0-300").rpartition("-")
    seeds = range(int(a or 0), int(b))
    n = len(seeds)
    have = QtGui.QFontDatabase.families()
    print("الخطوط:", [next((f for f in names if f in have), "بديل النظام") for names in FONTS])
    root = argv[1] if len(argv) > 1 else os.path.dirname(HERE)
    bad, total = run(root, seeds, argv[2] if len(argv) > 2 else None)
    print("%d شاشة، %d نصاً" % (n, total))
    fail = False
    shop, fields = run_shop(root, seeds, argv[2] if len(argv) > 2 else None)
    bad.update(shop)
    print("%d شاشة متجر، %d حقلاً" % (n, fields))
    for e in ("merged", "split", "box", "color", "stain", "frame", "field", "ink"):
        ss = bad.get(e, [])
        rate = 100.0 * len(ss) / n
        over = rate > LIMITS.get(e, 100)
        fail |= over
        print("%s %-7s %5.1f%%  %s" % ("✘" if over else "✔", e, rate, ss[:14]))
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
