# @arabizer-part indent=4
# ================= بطاقات واجهة المتجر: لكل صف شكله (العروض، الأكثر مبيعاً، الجديد…) =================
# الشكل: (نسبة ارتفاع الصورة إلى عرضها، ارتفاع ما تحتها، أقل عرض للبطاقة، أكثر عدد أعمدة، المسافة بينها)
SHOP_CARD = {"deal": (212 / 456, 72, 280, 3, 16), "rank": (0, 76, 420, 2, 40), "poster": (1.5, 72, 150, 6, 16),
             "feature": (0.8, 116, 280, 3, 24), "mini": (0, 112, 300, 3, 16), "small": (0.8, 52, 170, 5, 16),
             "tile": (9 / 16, 52, 210, 4, 16), "prime": (9 / 16, 100, 210, 4, 16),
             "thumb": (443 / 1372, 0, 100, 4, 12)}
SHOP_CARD_BIG = {"deal": 84, "rank": 92, "poster": 86, "feature": 140, "mini": 128, "small": 64, "tile": 64, "prime": 124, "thumb": 0}
_AR_LINE = int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)


def shop_iso(t, whole=None):
    """النص باتجاهه هو داخل سطر عربي: وإلا انتقلت «!» و«…» إلى أول الاسم الإنجليزي. whole: الفقرة التي منها السطر."""
    m = re.search(r"[A-Za-z\u00C0-\u024F]|[\u0590-\u08FF\u200F]", whole or t)
    return ("\u2067" if m and m.group() > "\u0500" else "\u2066") + t + "\u2069"


def shop_text(p, r, text, px, tone="text", bold=False, strike=False):
    """سطر واحد من يمين المستطيل، يُختصر إن طال. يعيد عرضه."""
    f = QtGui.QFont(p.font())
    f.setPixelSize(px)
    f.setWeight(QtGui.QFont.Weight.DemiBold if bold else QtGui.QFont.Weight.Normal)
    f.setStrikeOut(strike)
    p.setFont(f)
    p.setPen(QtGui.QColor(colors.get(tone, tone)))
    fm = QtGui.QFontMetrics(f)
    t = fm.elidedText(text or "", Qt.TextElideMode.ElideRight, int(r.width()))
    p.drawText(r, _AR_LINE, shop_iso(t))
    return fm.horizontalAdvance(t)


def shop_para(p, r, text, px, tone, lines):
    """فقرة محاذاة يميناً بعدد سطور محدود، آخرها ينتهي بـ «…» إن بقي نص. يعيد ارتفاعها."""
    f = QtGui.QFont(p.font())
    f.setPixelSize(px)
    f.setWeight(QtGui.QFont.Weight.Normal)
    f.setStrikeOut(False)
    fm, step = QtGui.QFontMetrics(f), round(px * 1.6)
    lay = QtGui.QTextLayout(text or "", f)
    o = QtGui.QTextOption()
    o.setWrapMode(QtGui.QTextOption.WrapMode.WordWrap)
    lay.setTextOption(o)
    lay.beginLayout()
    cuts = []
    while True:
        ln = lay.createLine()
        if not ln.isValid():
            break
        ln.setLineWidth(r.width())
        cuts.append(ln.textStart())
    lay.endLayout()
    p.setFont(f)
    p.setPen(QtGui.QColor(colors.get(tone, tone)))
    n = min(lines, len(cuts))
    for i in range(n):
        last = i == n - 1
        s = (text[cuts[i]:] if last else text[cuts[i]:cuts[i + 1]]).strip()
        p.drawText(QtCore.QRectF(r.x(), r.y() + i * step, r.width(), step), _AR_LINE,
                   shop_iso(fm.elidedText(s, Qt.TextElideMode.ElideRight, int(r.width())) if last else s, text))
    return n * step


def shop_chip(p, right, cy, text, px):
    """شريحة الخصم الذهبية، يمينها عند right ووسطها عند cy. تعيد عرضها."""
    f = QtGui.QFont(p.font())
    f.setPixelSize(px)
    f.setWeight(QtGui.QFont.Weight.DemiBold)
    f.setStrikeOut(False)
    p.setFont(f)
    w, h = QtGui.QFontMetrics(f).horizontalAdvance(text) + px, round(px * 1.7)
    r = QtCore.QRectF(right - w, cy - h / 2, w, h)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QtGui.QColor(colors["accent"]))
    k = 8 if px >= 20 else 4
    p.drawRoundedRect(r, k, k)
    p.setPen(QtGui.QColor(colors["on_accent"]))
    p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), "\u2066%s\u2069" % text)
    return w


def shop_cost(g):
    """السعر بلا الخصم: «مجانية» أو الرقم محصوراً باتجاهه، أو فارغ إن لم يذكره المتجر."""
    if g.get("free") or (g["shop"] == "itch" and not g.get("price")):
        return "مجانية"
    return "\u2066%s\u2069" % g["price"] if g.get("price") else ""


class ShopCard(QtWidgets.QAbstractButton):
    """لعبة في واجهة المتجر. الضغط يفتح صفحتها، والزر الأيمن قائمتها."""
    def __init__(self, main, g, style, rank=0):
        super().__init__()
        self.main, self.g, self.style_, self.rank = main, g, style, rank
        self._pm = (None, None)
        self.draw = {"deal": self._deal, "rank": self._rank, "poster": self._poster, "feature": self._feature,
                     "mini": self._mini, "small": self._small, "tile": self._small, "thumb": self._thumb}[style]
        self.setObjectName("shopCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setToolTip(g["title"])
        self.setAccessibleName("، ".join(x for x in ("%d" % rank if rank else "", g["title"], shop_cost(g), g.get("off") or "") if x))
        if style == "thumb":
            self.setCheckable(True)
        else:
            self.clicked.connect(lambda *_: main.shop_open_game(g))

    def contextMenuEvent(self, ev):
        self.main.shop_menu_for(self.g, ev.globalPos())

    def url(self):
        g = self.g
        return (g.get("hero") if self.style_ == "thumb" else g.get("tall") if self.style_ == "poster" else "") or g["image"]

    def art(self, p, r, k):
        """الصورة في مستطيلها بزوايا دائرية، ثم إطار ذهبي للمختارة أو التي عليها التركيز."""
        path = self.main.shop_art(self.url(), self.g["image"] if self.url() != self.g["image"] else self.g.get("image2") or "")
        d = self.devicePixelRatioF()
        w, h = round(r.width() * d), round(r.height() * d)
        key = (path, w, h)
        if self._pm[0] != key:
            pm = (portrait_cover if self.style_ == "poster" else wide_cover)(path, w, h, self.g["title"], round(k * d))
            pm.setDevicePixelRatio(d)
            self._pm = (key, pm)
        p.drawPixmap(r.topLeft(), self._pm[1])
        if self.style_ == "thumb":
            clip = QtGui.QPainterPath()
            clip.addRoundedRect(r, k, k)
            p.fillPath(clip, QtGui.QColor(12, 12, 13, 90 if self.isChecked() or self.underMouse() else 150))
        elif self.underMouse():
            clip = QtGui.QPainterPath()
            clip.addRoundedRect(r, k, k)
            p.fillPath(clip, QtGui.QColor(255, 255, 255, 18))

    def badge(self, p, r):
        t = self.main.shop_list.badge(self.g)
        if not t:
            return
        f = QtGui.QFont(p.font())
        f.setPixelSize(12)
        f.setWeight(QtGui.QFont.Weight.Normal)
        f.setStrikeOut(False)
        p.setFont(f)
        w = QtGui.QFontMetrics(f).horizontalAdvance(t) + 20
        b = QtCore.QRectF(r.right() - w - 8, r.y() + 8, w, 26)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QtGui.QColor(20, 20, 20, 225))
        p.drawRoundedRect(b, 13, 13)
        p.setPen(QtGui.QColor(DS_PALETTE["dark"]["ok"]))
        p.drawText(b, int(Qt.AlignmentFlag.AlignCenter), t)

    def paintEvent(self, ev):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        p.setFont(self.font())
        self.draw(p, self.g, float(self.width()), float(self.height()), 2 if BIGMODE["on"] else 0)
        if self.hasFocus() or self.isChecked():
            p.setPen(QtGui.QPen(QtGui.QColor(colors["accent"]), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QtCore.QRectF(self.rect()).adjusted(1, 1, -1, -1), 12, 12)

    def box(self, p, w, h):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QtGui.QColor(colors["panel"]))
        p.drawRoundedRect(QtCore.QRectF(0, 0, w, h), 12, 12)

    def _thumb(self, p, g, w, h, b):
        self.art(p, QtCore.QRectF(0, 0, w, h), 12)
        shop_text(p, QtCore.QRectF(12, h - 32 - b, w - 24, 24), g["title"], 14 + b, DS_PALETTE["dark"]["text"], True)

    def _deal(self, p, g, w, h, b):
        self.box(p, w, h)
        ah = w * SHOP_CARD["deal"][0]
        a = QtCore.QRectF(0, 0, w, ah)
        self.art(p, a, 12)
        self.badge(p, a)
        mid, cw = ah + (h - ah) / 2, 0
        if g.get("off"):
            f = QtGui.QFont(p.font())
            f.setPixelSize(20)
            f.setWeight(QtGui.QFont.Weight.DemiBold)
            cw = QtGui.QFontMetrics(f).horizontalAdvance(g["off"]) + 20
            shop_chip(p, 16 + cw, mid, g["off"], 20)
        x, tw = 16 + cw + 12, w - 16 - cw - 28
        shop_text(p, QtCore.QRectF(x, mid - 26 - b, tw, 24 + b), g["title"], 14 + b)
        n = shop_text(p, QtCore.QRectF(x, mid + 1, tw, 24 + b), shop_cost(g), 16 + b, "text", True)
        if g.get("base") and tw - n > 70:
            shop_text(p, QtCore.QRectF(x, mid + 1, tw - n - 8, 24 + b), "\u2066%s\u2069" % g["base"], 12 + b, "muted", strike=True)

    def _rank(self, p, g, w, h, b):
        r = QtCore.QRectF(w - 36, 0, 32, h)
        shop_text(p, r, str(self.rank), 20 + b, "muted", True)
        aw, ah = 120 + b * 8, (120 + b * 8) * SHOP_CARD["deal"][0]
        a = QtCore.QRectF(w - 44 - aw, (h - ah) / 2, aw, ah)
        self.art(p, a, 8)
        cost = shop_cost(g)
        f = QtGui.QFont(p.font())
        f.setPixelSize(14 + b)
        f.setWeight(QtGui.QFont.Weight.DemiBold)
        pw = QtGui.QFontMetrics(f).horizontalAdvance(cost) + 4
        shop_text(p, QtCore.QRectF(8, 0, pw, h), cost, 14 + b, "text", True)
        x0 = pw + 20
        if g.get("off"):
            f.setPixelSize(12 + b)
            cw = QtGui.QFontMetrics(f).horizontalAdvance(g["off"]) + 12 + b
            shop_chip(p, x0 + cw, h / 2, g["off"], 12 + b)
            x0 += cw + 12
        tw = a.x() - 16 - x0
        sub = self.main.shop_list.badge(g) or shop_rate(g) or g.get("genre") or ""
        y = h / 2 - (24 if sub else 12)
        shop_text(p, QtCore.QRectF(x0, y, tw, 24), g["title"], 14 + b)
        shop_text(p, QtCore.QRectF(x0, y + 24, tw, 22), sub, 12 + b, "ok" if self.main.shop_list.badge(g) else "muted")
        p.fillRect(QtCore.QRectF(0, h - 1, w, 1), QtGui.QColor(colors["border"]))

    def _poster(self, p, g, w, h, b):
        a = QtCore.QRectF(0, 0, w, w * 1.5)
        self.art(p, a, 12)
        self.badge(p, a)
        y = a.bottom() + 6
        shop_text(p, QtCore.QRectF(0, y, w, 22 + b), g["title"], 14 + b)
        shop_text(p, QtCore.QRectF(0, y + 22 + b, w, 20 + b), g.get("when") or "", 12 + b, "muted")
        n = shop_text(p, QtCore.QRectF(0, y + 42 + 2 * b, w, 22 + b), shop_cost(g), 13 + b)
        if g.get("off"):
            shop_chip(p, w - n - 8, y + 53 + 2.5 * b, g["off"], 12 + b)

    def _feature(self, p, g, w, h, b):
        a = QtCore.QRectF(0, 0, w, w * 0.8)
        self.art(p, a, 16)
        self.badge(p, a)
        y = a.bottom() + 10
        shop_text(p, QtCore.QRectF(0, y, w, 28 + b), g["title"], 20 + b, "text", True)
        shop_para(p, QtCore.QRectF(0, y + 30 + b, w, 48), g.get("short") or "", 14 + b, "muted", 2)
        n = shop_text(p, QtCore.QRectF(0, h - 26 - b, w, 24 + b), shop_cost(g), 14 + b, "text", True)
        if shop_engine_ok(g):
            f = QtGui.QFont(p.font())
            f.setPixelSize(12 + b)
            t = "يدعمها التعريب"
            tw = QtGui.QFontMetrics(f).horizontalAdvance(t) + 6
            if tw < w - n - 12:
                shop_text(p, QtCore.QRectF(0, h - 26 - b, tw, 24 + b), t, 12 + b, "ok")

    def _mini(self, p, g, w, h, b):
        self.box(p, w, h)
        ah = h - 24
        aw = ah * 1.25
        self.art(p, QtCore.QRectF(w - 12 - aw, 12, aw, ah), 8)
        tw = w - aw - 40
        y = h / 2 - 36 - b
        shop_text(p, QtCore.QRectF(12, y, tw, 24), g["title"], 14 + b)
        shop_text(p, QtCore.QRectF(12, y + 24, tw, 22), g.get("short") or g.get("dev") or "", 12 + b, "muted")
        n = shop_text(p, QtCore.QRectF(12, y + 48, tw, 24), shop_cost(g) or shop_rate(g), 14 + b, "text", True)
        if g.get("off"):
            shop_chip(p, 12 + tw - n - 8, y + 60, g["off"], 12 + b)

    def _small(self, p, g, w, h, b):
        a = QtCore.QRectF(0, 0, w, w * SHOP_CARD[self.style_][0])
        self.art(p, a, 12)
        self.badge(p, a)
        y = a.bottom() + 6
        shop_text(p, QtCore.QRectF(0, y, w, 22 + b), g["title"], 14 + b)
        t = "، ".join(x for x in (g.get("ver") and "\u2068%s\u2069" % g["ver"], g.get("when")) if x) if self.style_ == "tile" else \
            "%s%s" % (g.get("engine") or "", "، يدعمها التعريب" if shop_engine_ok(g) else "")
        shop_text(p, QtCore.QRectF(0, y + 22 + b, w, 20 + b), "\u200f" + t, 12 + b, "muted")


class PrimeCard(QtWidgets.QWidget):
    """لعبة من ألعاب Prime: صورتها ومنصتها، وتحتها زرها. لعبة GOG زرها الثاني يفتح صفحة تفعيل الرمز."""
    def __init__(self, main, g):
        super().__init__()
        self.main, self.g = main, g
        g["when"] = STORE_NAMES.get(g["on"], "")
        self.card = ShopCard(main, g, "tile")
        self.get = button("", "pillBtn", lambda: main.shop_download(g))
        self.code = button("فعّل الرمز", "quiet", lambda: main.free_claim(g, GOG_REDEEM), "يفتح صفحة تفعيل الرموز في GOG")
        for w in (self.card, self.get, self.code):
            w.setParent(self)
        self.sync()

    def sync(self):
        t = self.main.shop_action_text(self.g)
        self.get.setText(t)
        self.get.setAccessibleName("%s: %s" % (t, self.g["title"]))
        self.code.setAccessibleName("فعّل الرمز في GOG: " + self.g["title"])
        self.code.setVisible(self.g["on"] == "gog" and self.g["key"] not in self.main.stores_games)
        self.place()
        self.card.update()

    def place(self):
        w, x = self.width(), self.width()
        self.card.setGeometry(0, 0, w, round(w * 9 / 16) + (SHOP_CARD_BIG["tile"] if BIGMODE["on"] else SHOP_CARD["tile"][1]))
        h = self.get.sizeHint().height()
        for b in (self.get, self.code):
            s = b.sizeHint()
            b.setGeometry(x - s.width(), self.height() - h, s.width(), h)
            x -= s.width() + 8

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.place()


class ShopRow(QtWidgets.QWidget):
    """صف بطاقات من شكل واحد، يبدأ من اليمين. ما لا يملأ سطراً كاملاً يُخفى، والترتيب المرقّم عمودان من أعلى لأسفل."""
    def __init__(self, cards, style):
        super().__init__()
        self.cards, self.style_ = cards, style
        for c in cards:
            c.setParent(self)

    def place(self):
        ratio, foot, minw, most, gap = SHOP_CARD[self.style_]
        foot = SHOP_CARD_BIG[self.style_] if BIGMODE["on"] else foot
        n, w = len(self.cards), self.width()
        cols = max(1, min(most, n, (w + gap) // (minw + gap)))
        cw = (w - gap * (cols - 1)) // cols
        ch = round(cw * ratio) + foot
        if self.style_ == "rank":
            rows = -(-n // cols)
            show, vg = n, 0
        else:
            show, vg = n if self.style_ == "prime" else n // cols * cols, gap
            rows = -(-show // cols)
        for i, c in enumerate(self.cards):
            r, k = (i % rows, i // rows) if self.style_ == "rank" else divmod(i, cols)
            c.setVisible(i < show)
            c.setGeometry(w - (cw + gap) * k - cw, r * (ch + vg), cw, ch)
        self.setFixedHeight(rows * ch + (rows - 1) * vg)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if ev.size().width() != ev.oldSize().width():
            self.place()


class ShopHero(QtWidgets.QWidget):
    """اللعبة البارزة: صورتها العريضة واسمها ووصفها وسعرها، وتحتها ألعاب أخرى يختار منها اللاعب. لا تتبدل وحدها."""
    def __init__(self, main, games):
        super().__init__()
        self.main, self.games, self.cur = main, games, 0
        self._pm = (None, None)
        self.buy = button("", "accentPill", lambda: main.shop_download(self.g))
        self.more = button("صفحة اللعبة", "heroBtn", lambda: main.shop_open_game(self.g))
        for b in (self.buy, self.more):
            b.setParent(self)
        self.thumbs = [ShopCard(main, g, "thumb") for g in games]
        for i, t in enumerate(self.thumbs):
            t.clicked.connect(lambda *_, i=i: self.pick(i))
        self.row = ShopRow(self.thumbs, "thumb")
        self.row.setParent(self)
        self.row.setVisible(len(games) > 1)
        self.pick(0)

    @property
    def g(self):
        return self.games[self.cur]

    def pick(self, i):
        self.cur = i
        for k, t in enumerate(self.thumbs):
            t.setChecked(k == i)
        self.sync()

    def sync(self):
        """زر الشراء يتبع حال اللعبة: تملكها، أو في مكتبتك، أو تُشترى."""
        self.buy.setText(self.main.shop_action_text(self.g))
        self.more.setVisible(self.g["shop"] != "epic")  # زره الأول يفتح صفحتها
        self.place()
        self.update()

    def place(self):
        w = self.width()
        self.h = max(320, min(440, round(w * 0.36)))
        one = w < 640
        self.tw = w - 48 if one else min(440, round(w * 0.42))
        self.right = w - (24 if one else 40)
        x = self.right
        for b in (self.buy, self.more):
            s = b.sizeHint()
            bw = s.width()
            b.setGeometry(x - bw, self.h - 44 - 32, bw, 44)
            x -= bw + 12
        self.row.setGeometry(0, self.h + 12, w, 10)
        self.row.place()
        self.setFixedHeight(self.h + (12 + self.row.height() if len(self.games) > 1 else 0))

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if ev.size().width() != ev.oldSize().width():
            self.place()

    def mousePressEvent(self, ev):
        ev.accept()  # وإلا ذهبت الضغطة إلى الصفحة ولم يصل رفعها هنا

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton and self.rect().contains(ev.position().toPoint()) and ev.position().y() < self.h:
            self.main.shop_open_game(self.g)

    def contextMenuEvent(self, ev):
        self.main.shop_menu_for(self.g, ev.globalPos())

    def paintEvent(self, ev):
        g, w, h = self.g, self.width(), self.h
        dark = DS_PALETTE["dark"]
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setFont(self.font())
        d = self.devicePixelRatioF()
        path = self.main.shop_art(g.get("hero") or g["image"], g["image"])
        key = (path, round(w * d), round(h * d))
        if self._pm[0] != key:
            pm = wide_cover(path, key[1], key[2], "", round(16 * d))
            pm.setDevicePixelRatio(d)
            self._pm = (key, pm)
        p.drawPixmap(0, 0, self._pm[1])
        # ظل من اليمين يكفي عرض النص، ليُقرأ فوق أي صورة وفي المظهرين
        clip = QtGui.QPainterPath()
        clip.addRoundedRect(QtCore.QRectF(0, 0, w, h), 16, 16)
        gr = QtGui.QLinearGradient(w, 0, w - (w - self.right + self.tw) * 1.5, 0)
        for at, a in ((0, 240), (0.55, 215), (1, 0)):
            gr.setColorAt(at, QtGui.QColor(12, 12, 13, a))
        p.fillPath(clip, gr)
        x, tw, b = self.right - self.tw, self.tw, 2 if BIGMODE["on"] else 0
        y = h - 76 - 48  # من أسفل لأعلى: السعر فوق الزرين، ثم التقييم، ثم الوصف، ثم الاسم
        right = float(self.right)
        if g.get("off"):
            right -= shop_chip(p, right, y + 17, g["off"], 20) + 12
        n = shop_text(p, QtCore.QRectF(x, y, right - x, 34), shop_cost(g), 20, dark["text"], True)
        if g.get("base"):
            shop_text(p, QtCore.QRectF(x, y, right - x - n - 12, 34), "\u2066%s\u2069" % g["base"], 14, dark["muted"], strike=True)
        sub = "، ".join(t for t in (self.main.shop_list.badge(g), g["key"].startswith("epic-free:") and free_until_text(g["until"]), shop_rate(g),
                                   g.get("genre") or g.get("engine") or "") if t)
        if sub:
            y += 8 if not shop_cost(g) else -32  # متجر بلا أسعار: التقييم مكان السعر
            shop_text(p, QtCore.QRectF(x, y, tw, 24), sub, 13 + b, dark["muted"])
        lines = min(4, max(0, (y - 24 - 48) // 26))
        text = g.get("short") or ""
        probe = QtCore.QRectF(x, 0, tw, 10)
        if text and lines:
            f = QtGui.QFont(self.font())
            f.setPixelSize(16)
            need = QtGui.QFontMetrics(f).boundingRect(QtCore.QRect(0, 0, int(tw), 2000), int(Qt.TextFlag.TextWordWrap), text)
            lines = min(lines, max(1, round(need.height() / QtGui.QFontMetrics(f).lineSpacing())))
            y -= lines * 26 + 12
            probe.moveTop(y)
            shop_para(p, probe, text, 16, "#D6D6D6", lines)
        shop_text(p, QtCore.QRectF(x, y - 52, tw, 44), g["title"], 32 if tw > 340 else 26, dark["text"], True)


