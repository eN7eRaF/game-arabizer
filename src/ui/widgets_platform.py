# @arabizer-part indent=4
# ================= عناصر مرسومة لبطاقة حساب المنصة: خلفيتها، الصورة وحولها حالتك، ووجوه الأصدقاء =================
def round_pixmap(pm, size, dpr, circle=True, radius=0):
    """الصورة مقصوصة من وسطها بمقاس size وبحواف دائرية، بدقة الشاشة."""
    n = int(size * dpr)
    out = QtGui.QPixmap(n, n)
    out.fill(Qt.GlobalColor.transparent)
    s = pm.scaled(n, n, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
    p = QtGui.QPainter(out)
    p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    path = QtGui.QPainterPath()
    if circle:
        path.addEllipse(0, 0, n, n)
    else:
        path.addRoundedRect(0, 0, n, n, radius * dpr, radius * dpr)
    p.setClipPath(path)
    p.drawPixmap(-(s.width() - n) // 2, -(s.height() - n) // 2, s)
    p.end()
    out.setDevicePixelRatio(dpr)
    return out


class PlatformCardFrame(QtWidgets.QFrame):
    """إطار البطاقة، وفي أعلاه ضوء خفيف بلون صورة الحساب."""
    def __init__(self):
        super().__init__()
        self.tone = None

    def set_tone(self, c):
        self.tone = c
        self.update()

    def paintEvent(self, ev):
        super().paintEvent(ev)
        if self.tone is None:
            return
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        path = QtGui.QPainterPath()
        path.addRoundedRect(QtCore.QRectF(self.rect()).adjusted(1, 1, -1, -1), 15, 15)
        p.setClipPath(path)
        g = QtGui.QRadialGradient(QtCore.QPointF(self.width() * 0.85, 0), self.width() * 0.95)
        c = self.tone
        g.setColorAt(0.0, QtGui.QColor(c.red(), c.green(), c.blue(), 70))
        g.setColorAt(1.0, QtGui.QColor(c.red(), c.green(), c.blue(), 0))
        p.fillRect(self.rect(), QtGui.QBrush(g))
        p.end()


class AccountAvatar(QtWidgets.QWidget):
    """صورة الحساب: حلقة بلون حالة الظهور، ومستوى الحساب شارة ذهبية على حافتها السفلى."""
    S = 64

    def __init__(self):
        super().__init__()
        self.setFixedSize(self.S + 8, self.S + 16)
        self.pm, self.letter, self.level, self.ring = None, "", "", "muted"

    def set_image(self, path, letter=""):
        pm = QtGui.QPixmap(path) if path else QtGui.QPixmap()
        self.pm, self.letter = (None if pm.isNull() else pm), letter
        self.update()

    def set_level(self, text):
        self.level = str(text or "")
        self.setAccessibleName("مستوى الحساب %s" % self.level if self.level else "صورة الحساب")
        self.setToolTip("مستوى الحساب في Steam: %s" % self.level if self.level else "")
        self.update()

    def set_ring(self, key):
        self.ring = key
        self.update()

    def paintEvent(self, ev):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        box = QtCore.QRectF(4, 4, self.S, self.S)
        ring = QtGui.QColor(colors[self.ring])
        if self.ring == "muted":
            ring.setAlpha(110)
        p.setPen(QtGui.QPen(ring, 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(box.adjusted(-2, -2, 2, 2))
        inner = box.adjusted(3, 3, -3, -3)
        if self.pm is not None:
            p.drawPixmap(inner.topLeft(), round_pixmap(self.pm, inner.width(), self.devicePixelRatioF()))
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QtGui.QColor(colors["panel3"]))
            p.drawEllipse(inner)
            p.setPen(QtGui.QColor(colors["text"]))
            f = QtGui.QFont(self.font())
            f.setPixelSize(22)
            p.setFont(f)
            p.drawText(inner, int(Qt.AlignmentFlag.AlignCenter), self.letter)
        if self.level:
            f = QtGui.QFont(self.font())
            f.setPixelSize(12)
            f.setWeight(QtGui.QFont.Weight.Bold)
            p.setFont(f)
            w = max(26, QtGui.QFontMetrics(f).horizontalAdvance(self.level) + 14)
            r = QtCore.QRectF((self.width() - w) / 2, self.S - 5, w, 20)
            p.setPen(QtGui.QPen(QtGui.QColor(colors["panel"]), 2))
            p.setBrush(QtGui.QColor(colors["accent"]))
            p.drawRoundedRect(r, 10, 10)
            p.setPen(QtGui.QColor(colors["on_accent"]))
            p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), self.level)
        p.end()


class FaceRow(QtWidgets.QWidget):
    """وجوه دائرية متداخلة (الأصدقاء المتصلون الآن). faces: [(مسار الصورة أو None، الاسم)]."""
    def __init__(self, size=26, back="panel2"):
        super().__init__()
        self.size_, self.back, self.faces = size, back, []
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFixedSize(0, size)

    def set_faces(self, faces):
        self.faces = [(QtGui.QPixmap(p) if p else QtGui.QPixmap(), n) for p, n in faces]
        s = self.size_
        self.setFixedSize(s + (len(faces) - 1) * int(s * 0.68) if faces else 0, s)
        self.update()

    def paintEvent(self, ev):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        s, step = self.size_, int(self.size_ * 0.68)
        for i in range(len(self.faces) - 1, -1, -1):  # الأول (من يلعب) فوق الباقين، وهو في بداية السطر
            pm, name = self.faces[i]
            r = QtCore.QRectF(self.width() - s - i * step, 0, s, s)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QtGui.QColor(colors[self.back]))
            p.drawEllipse(r)
            q = r.adjusted(2, 2, -2, -2)
            if not pm.isNull():
                p.drawPixmap(q.topLeft(), round_pixmap(pm, q.width(), self.devicePixelRatioF()))
                continue
            p.setBrush(QtGui.QColor.fromHsv(sum(map(ord, name)) * 37 % 360, 90, 120))
            p.drawEllipse(q)
            f = QtGui.QFont(self.font())
            f.setPixelSize(int(s * 0.42))
            p.setFont(f)
            p.setPen(QtGui.QColor("#FFFFFF"))
            p.drawText(q, int(Qt.AlignmentFlag.AlignCenter), name[:1].upper())
        p.end()


def dot_icon(color, size=10, gap=0):
    """نقطة حالة قبل نص عربي أو اسم. gap: فراغ بينها وبين النص (على يسارها)."""
    pm = QtGui.QPixmap((size + gap) * 2, size * 2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QtGui.QColor(color))
    p.drawEllipse(gap * 2 + 1, 1, size * 2 - 2, size * 2 - 2)
    p.end()
    pm.setDevicePixelRatio(2)
    return QtGui.QIcon(pm)
