# @arabizer-part indent=4
# ---------------------------------------------------------------
class Bridge(QtCore.QObject):
    log = Signal(str)
    status = Signal(str)
    progress = Signal(int, int)
    stage = Signal(int)
    finished = Signal(object)
    failed = Signal(str)
    live = Signal(str, str)
    ui = Signal(object)  # تنفيذ دالة على الخيط الرئيسي

# ---------------------------------------------------------------
class TextModel(QtCore.QAbstractTableModel):
    HEAD = ["#", "النص الأصلي", "الترجمة العربية", "الحالة"]
    edited = Signal()

    def __init__(self):
        super().__init__()
        self.rows, self.mem, self._tok = [], {}, {}

    def load(self, rows, mem):
        self.beginResetModel()
        self.rows, self.mem, self._tok = list(rows), mem, {}
        self.endResetModel()

    def tokens(self, s):
        t = self._tok.get(s)
        if t is None:
            t = self._tok[s] = protect(s)[1]
        return t

    def state(self, s):
        t = self.mem.get(s)
        if not t:
            return 0
        return 2 if any(x not in t for x in self.tokens(s)) else 1

    def rowCount(self, parent=QtCore.QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QtCore.QModelIndex()):
        return 4

    def headerData(self, sec, orient, role=Qt.ItemDataRole.DisplayRole):
        if orient == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self.HEAD[sec]
        return None

    def data(self, idx, role=Qt.ItemDataRole.DisplayRole):
        if not idx.isValid():
            return None
        s, c = self.rows[idx.row()], idx.column()
        if role == Qt.ItemDataRole.DisplayRole:
            if c == 0:
                return idx.row() + 1
            if c == 1:
                return s.replace("\n", " ⏎ ")
            if c == 2:
                return self.mem.get(s, "").replace("\n", " ⏎ ")
            return ["⏳ غير مترجم", "✔ مترجم", "⚠ وسوم ناقصة"][self.state(s)]
        if role == Qt.ItemDataRole.EditRole and c == 2:
            return self.mem.get(s, "")
        if role == Qt.ItemDataRole.ToolTipRole and c in (1, 2):
            return s if c == 1 else self.mem.get(s, "")
        if role == Qt.ItemDataRole.ForegroundRole and c == 3:
            return QtGui.QColor([colors["muted"], colors["ok"], colors["warn"]][self.state(s)])
        if role == Qt.ItemDataRole.TextAlignmentRole and c == 1:
            return int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        if role == Qt.ItemDataRole.UserRole:
            return s
        return None

    def flags(self, idx):
        f = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        if idx.column() == 2:
            f |= Qt.ItemFlag.ItemIsEditable
        return f

    def setData(self, idx, value, role=Qt.ItemDataRole.EditRole):
        if role != Qt.ItemDataRole.EditRole or idx.column() != 2:
            return False
        s = self.rows[idx.row()]
        v = str(value)
        if v.strip():
            self.mem[s] = v
        else:
            self.mem.pop(s, None)
        self.dataChanged.emit(self.index(idx.row(), 0), self.index(idx.row(), 3))
        self.edited.emit()
        return True

    def refresh(self):
        if self.rows:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.rows) - 1, 3))

    def counts(self):
        st = [self.state(s) for s in self.rows]
        return len(st), st.count(1) + st.count(2), st.count(2)

class FilterModel(QtCore.QSortFilterProxyModel):
    def __init__(self):
        super().__init__()
        self.text, self.mode = "", 0
        self.flag_set = set()  # (ليس self.flags: هذا اسم دالة في Qt، وتغطيتها تعطل البرنامج)

    def set(self, text=None, mode=None):
        if text is not None:
            self.text = text.lower()
        if mode is not None:
            self.mode = mode
        self.invalidateFilter()

    def filterAcceptsRow(self, r, parent):
        m = self.sourceModel()
        s = m.rows[r]
        st = m.state(s)
        if self.mode == 1 and st != 0:
            return False
        if self.mode == 2 and st != 1:
            return False
        if self.mode == 3 and st != 2:
            return False
        if self.mode == 4 and s not in self.flag_set:
            return False
        if self.text:
            return self.text in s.lower() or self.text in m.mem.get(s, "").lower()
        return True

# ---------------------------------------------------------------
def card():
    f = QtWidgets.QFrame()
    f.setObjectName("card")
    return f

def label(text, name=None, wrap=False):
    lb = QtWidgets.QLabel(text)
    if name:
        lb.setObjectName(name)
    lb.setWordWrap(wrap)
    return lb

def button(text, name=None, cb=None, tip=None):
    b = QtWidgets.QPushButton(text)
    if name:
        b.setObjectName(name)
    if cb:
        b.clicked.connect(lambda *_: cb())
    if tip:
        b.setToolTip(tip)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b

def repolish(w):
    w.style().unpolish(w)
    w.style().polish(w)

# ---------------------------------------------------------------
# ---------------------------------------------------------------

def make_cover(path, w, h, name, engine):
    import hashlib
    canvas = QtGui.QPixmap(w, h)
    canvas.fill(Qt.GlobalColor.transparent)
    p = QtGui.QPainter(canvas)
    p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
    clip = QtGui.QPainterPath()
    clip.addRoundedRect(QtCore.QRectF(0, 0, w, h), 12, 12)
    p.setClipPath(clip)
    pm = QtGui.QPixmap(path) if path else QtGui.QPixmap()
    hue = int(hashlib.md5((name or "?").encode("utf-8")).hexdigest()[:4], 16) % 360
    icon_mode = (not pm.isNull()) and pm.width() < w * 0.8 and pm.height() < h * 0.55
    if not pm.isNull() and not icon_mode:
        s = pm.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
        p.drawPixmap((w - s.width()) // 2, (h - s.height()) // 2, s)
    else:
        g = QtGui.QLinearGradient(0, 0, w, h)
        g.setColorAt(0, QtGui.QColor.fromHsv(hue, 150, 210))
        g.setColorAt(1, QtGui.QColor.fromHsv((hue + 50) % 360, 200, 70))
        p.fillRect(0, 0, w, h, g)
        p.setPen(QtGui.QColor("white"))
        f = p.font()
        if icon_mode:
            s = pm.scaled(int(w * 0.55), int(w * 0.55), Qt.AspectRatioMode.KeepAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap((w - s.width()) // 2, 46, s)
            top = 60 + s.height()
        else:
            f.setPointSize(42)
            p.setFont(f)
            p.drawText(QtCore.QRectF(0, 34, w, 110), int(Qt.AlignmentFlag.AlignCenter), ENGINE_ICON.get(engine, "🎮"))
            top = 150
        f.setPointSize(15)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QtCore.QRectF(14, top, w - 28, h - top - 10),
                   int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap), name or "")
    # تدرّج سفلي خفيف لشارة المحرك
    g2 = QtGui.QLinearGradient(0, h - 60, 0, h)
    g2.setColorAt(0, QtGui.QColor(0, 0, 0, 0))
    g2.setColorAt(1, QtGui.QColor(0, 0, 0, 150))
    p.fillRect(0, h - 60, w, 60, g2)
    p.end()
    return canvas

# ---- أيقونات خطية بسيطة (SVG) ----
ICON_SVG = {
    "power": '<path d="M12 3v9"/><path d="M6.4 6.6a8 8 0 1 0 11.2 0"/>',
    "library": '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/>'
               '<rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
    "translate": '<path d="M4 5h9M8.5 3v2M6 5c0 4 3 7 6 8M11 5c0 4-3 7-6 8"/><path d="M13 21l4-9 4 9M14.5 18h5"/>',
    "book": '<path d="M4 4h6a3 3 0 0 1 3 3v13a2 2 0 0 0-2-2H4z"/><path d="M20 4h-6a3 3 0 0 0-3 3v13a2 2 0 0 1 2-2h7z"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1'
                'M4.9 19.1L7 17M17 7l2.1-2.1"/>',
    "theme": '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
    "ops": '<path d="M12 3v11M7.5 9.5L12 14l4.5-4.5"/><path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"/>',
    "back": '<path d="M9 5l7 7-7 7"/>',
    "play": '<path d="M8 5.5v13l10.5-6.5z" fill="#1A1A1C" stroke="#1A1A1C"/>',
    "stop": '<rect x="7" y="7" width="10" height="10" rx="2" fill="#1A1A1C" stroke="#1A1A1C"/>',
    "trash": '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
    "dots": '<circle cx="12" cy="5" r="1.4"/><circle cx="12" cy="12" r="1.4"/><circle cx="12" cy="19" r="1.4"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "refresh": '<path d="M20 11a8 8 0 0 0-14.5-4.5L4 8M4 4v4h4M4 13a8 8 0 0 0 14.5 4.5L20 16M20 20v-4h-4"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
    "file": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/>',
    "radar": '<path d="M12 12l6-6"/><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4.5"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.6 2.6L16 9.5"/>',
    "disk": '<rect x="3" y="6" width="18" height="12" rx="3"/><path d="M3 13h18"/><circle cx="17" cy="15.5" r=".6"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><circle cx="12" cy="7.8" r=".6"/>',
    "bolt": '<path d="M13 3L5 13h6l-1 8 8-10h-6z"/>',
    "chart": '<path d="M5 20V11M10 20V5M15 20v-7M20 20v-4"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "list": '<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="4.5" cy="18" r="1"/>',
    "square": '<rect x="6.5" y="6.5" width="11" height="11" rx="2.5"/>',
    "store": '<path d="M5 8h14l-1.2 12.2a1 1 0 0 1-1 .8H7.2a1 1 0 0 1-1-.8z"/><path d="M9 10V7a3 3 0 0 1 6 0v3"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
}

def make_icon(name, color="#C9CDD6", size=24):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 24 24" fill="none" '
           'stroke="%s" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">%s</svg>'
           % (size, size, color, ICON_SVG.get(name, "")))
    pm = QtGui.QPixmap()
    try:
        pm.loadFromData(svg.encode("utf-8"), "SVG")
    except Exception:  # noqa
        return QtGui.QIcon()
    return QtGui.QIcon(pm) if not pm.isNull() else QtGui.QIcon()

def pill(text, tone=None):
    lb = QtWidgets.QLabel(text)
    lb.setObjectName("pill")
    if tone:
        lb.setProperty("tone", tone)
    return lb

def _qc(k, d):
    try:
        return QtGui.QColor(colors.get(k, d))
    except Exception:  # noqa
        return QtGui.QColor(d)

class FancyProgress(QtWidgets.QProgressBar):
    """شريط تقدم مرسوم: مسار دائري، تعبئة متدرجة تتحرك بنعومة، ولمعة تمر عليها أثناء العمل،
        وشريحة منزلقة حين لا يُعرف العدد بعد."""
    changed = Signal()

    def __init__(self, h=8):
        super().__init__()
        self.setTextVisible(False)
        self.setFixedHeight(h)
        self._shown = 0.0   # النسبة المعروضة (تلحق بالحقيقية بنعومة)
        self._phase = 0.0
        self._tm = QtCore.QTimer(self)
        self._tm.setInterval(16)
        self._tm.timeout.connect(self._tick)

    def ratio(self):
        mx, mn = self.maximum(), self.minimum()
        if mx <= mn:
            return None
        return max(0.0, min(1.0, (self.value() - mn) / float(mx - mn)))

    def setRange(self, a, b):
        super().setRange(a, b)
        self._kick()

    def setValue(self, v):
        super().setValue(v)
        self._kick()

    def _kick(self):
        self.changed.emit()
        if not self._tm.isActive():
            self._tm.start()
        self.update()

    def showEvent(self, e):
        super().showEvent(e)
        self._kick()

    def hideEvent(self, e):
        super().hideEvent(e)
        self._tm.stop()

    def _tick(self):
        r = self.ratio()
        self._phase = (self._phase + 0.012) % 1.0
        if r is not None:
            d = r - self._shown
            self._shown = r if abs(d) < 0.002 else self._shown + d * 0.14
            if r >= 1.0 and abs(d) < 0.002:  # اكتمل: لا حاجة للحركة
                self._tm.stop()
            elif r <= 0.0 and abs(d) < 0.002 and self.value() <= self.minimum() and self.maximum() > 1:
                pass
        if not self.isVisible():
            self._tm.stop()
        self.update()

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        rc = QtCore.QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        rad = rc.height() / 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_qc("panel2", "#262628"))
        p.drawRoundedRect(rc, rad, rad)
        a1, a2 = _qc("accent", "#7FE3C9"), _qc("accent2", "#9BEBD6")
        r = self.ratio()
        path = QtGui.QPainterPath()
        path.addRoundedRect(rc, rad, rad)
        p.setClipPath(path)
        if r is None:  # غير محدد: شريحة تنزلق ذهاباً وإياباً
            w = rc.width() * 0.28
            t = self._phase
            x = rc.left() + (rc.width() + w) * t - w
            g = QtGui.QLinearGradient(x, 0, x + w, 0)
            c0 = QtGui.QColor(a1)
            c0.setAlpha(0)
            g.setColorAt(0, c0)
            g.setColorAt(0.5, a1)
            g.setColorAt(1, c0)
            p.setBrush(g)
            p.drawRoundedRect(QtCore.QRectF(x, rc.top(), w, rc.height()), rad, rad)
            if not self._tm.isActive() and self.isVisible():
                self._tm.start()
            return
        w = rc.width() * self._shown
        if w <= 0.5:
            return
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        fr = QtCore.QRectF(rc.right() - w if rtl else rc.left(), rc.top(), w, rc.height())
        g = QtGui.QLinearGradient(fr.left(), 0, fr.right(), 0)
        g.setColorAt(0, a2 if rtl else a1)
        g.setColorAt(1, a1 if rtl else a2)
        p.setBrush(g)
        p.drawRoundedRect(fr, rad, rad)
        if self._shown < 0.999:  # لمعة تمر على الجزء المعبّأ أثناء العمل
            sw = max(30.0, fr.width() * 0.35)
            t = self._phase
            x = (fr.right() - (fr.width() + sw) * t) if rtl else (fr.left() + (fr.width() + sw) * t - sw)
            sg = QtGui.QLinearGradient(x, 0, x + sw, 0)
            cw = QtGui.QColor(255, 255, 255, 0)
            sg.setColorAt(0, cw)
            sg.setColorAt(0.5, QtGui.QColor(255, 255, 255, 90))
            sg.setColorAt(1, cw)
            p.save()
            cp = QtGui.QPainterPath()
            cp.addRoundedRect(fr, rad, rad)
            p.setClipPath(cp)
            p.setBrush(sg)
            p.drawRect(QtCore.QRectF(x, fr.top(), sw, fr.height()))
            p.restore()
            if not self._tm.isActive() and self.isVisible():
                self._tm.start()

class SpinRing(QtWidgets.QWidget):
    """مؤشر دائري: قوس يدور أثناء العمل، وعلامة صح متحركة عند الاكتمال."""
    def __init__(self, bar, busy_fn, size=40):
        super().__init__()
        self.bar, self.busy_fn = bar, busy_fn
        self.setFixedSize(size, size)
        self._a = 0.0
        self._done_t = 0.0
        self._tm = QtCore.QTimer(self)
        self._tm.setInterval(16)
        self._tm.timeout.connect(self._tick)
        self._tm.start()

    def _state(self):
        try:
            busy = bool(self.busy_fn())
        except Exception:  # noqa
            busy = False
        r = self.bar.ratio()
        if busy:
            return "busy"
        return "done" if (r is not None and r >= 1.0) else "idle"

    def _tick(self):
        if not self.isVisible():
            return
        st = self._state()
        if st == "busy":
            self._a = (self._a + 6.0) % 360
            self._done_t = 0.0
        elif st == "done" and self._done_t < 1.0:
            self._done_t = min(1.0, self._done_t + 0.06)
        else:
            return
        self.update()

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        st = self._state()
        rc = QtCore.QRectF(self.rect()).adjusted(4, 4, -4, -4)
        acc = _qc("accent", "#7FE3C9")
        track = _qc("panel2", "#262628")
        pen = QtGui.QPen(track, 3.2)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if st == "done":
            t = self._done_t
            ease = 1 - (1 - t) ** 3
            p.setPen(Qt.PenStyle.NoPen)
            bg = QtGui.QColor(acc)
            p.setBrush(bg)
            c = rc.center()
            rr = rc.width() / 2 * (0.6 + 0.4 * ease)
            p.drawEllipse(c, rr, rr)
            ck = QtGui.QPainterPath()
            s_ = rc.width() / 24.0
            pts = [QtCore.QPointF(rc.left() + 7 * s_, rc.top() + 12.5 * s_),
                   QtCore.QPointF(rc.left() + 10.5 * s_, rc.top() + 16 * s_),
                   QtCore.QPointF(rc.left() + 17 * s_, rc.top() + 8.5 * s_)]
            ck.moveTo(pts[0])
            ck.lineTo(pts[1])
            ck.lineTo(pts[2])
            cpen = QtGui.QPen(_qc("on_accent", "#121214"), 2.6)
            cpen.setCapStyle(Qt.PenCapStyle.RoundCap)
            cpen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(cpen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            L = ck.length()
            if L > 0 and ease < 1:
                cpen.setDashPattern([L * ease / 2.6, 1000])
                p.setPen(cpen)
            p.drawPath(ck)
            return
        p.drawEllipse(rc)
        if st == "busy":
            g = QtGui.QConicalGradient(rc.center(), -self._a)
            c0 = QtGui.QColor(acc)
            c0.setAlpha(0)
            g.setColorAt(0.0, acc)
            g.setColorAt(0.75, c0)
            g.setColorAt(1.0, c0)
            pen = QtGui.QPen(QtGui.QBrush(g), 3.2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawArc(rc, int(-self._a * 16), int(-270 * 16))

class NavFx(QtCore.QObject):
    """حركة أيقونات الشريط الجانبي: تكبر قليلاً بارتداد عند التمرير وتنضغط عند النقر،
        ومؤشر جانبي ينزلق إلى الزر المختار."""
    def __init__(self, rail, base=20, hover=24):
        super().__init__(rail)
        self.rail, self.base, self.hover = rail, base, hover
        self.anims = {}
        self.ind = QtWidgets.QFrame(rail)
        self.ind.setObjectName("navInd")
        self.ind.setFixedSize(4, 0)
        self.ind.hide()
        self.ind_anim = None
        self.cur = None
        rail.installEventFilter(self)

    def add(self, b, checkable=False):
        b.installEventFilter(self)
        b.setIconSize(QtCore.QSize(self.base, self.base))
        if checkable:
            b.toggled.connect(lambda on, b=b: on and self.point(b))

    def _size(self, b, to, ms=220, curve=QtCore.QEasingCurve.Type.OutBack):
        old = self.anims.get(b)
        if old is not None:
            old.stop()
        an = QtCore.QVariantAnimation(self)
        an.setStartValue(float(b.iconSize().width()))
        an.setEndValue(float(to))
        an.setDuration(ms)
        an.setEasingCurve(curve)
        an.valueChanged.connect(lambda v, b=b: b.setIconSize(QtCore.QSize(int(round(v)), int(round(v)))))
        self.anims[b] = an
        an.start()

    def point(self, b, animate=True):
        self.cur = b
        if not b.isVisible() or b.height() <= 0:
            QtCore.QTimer.singleShot(50, lambda: self.cur is b and self.point(b, False))
            return
        h = 22
        y = b.mapTo(self.rail, QtCore.QPoint(0, 0)).y() + (b.height() - h) // 2
        x = self.rail.width() - 6
        target = QtCore.QRect(x, y, 4, h)
        self.ind.show()
        self.ind.raise_()
        if not animate or self.ind.height() == 0:
            self.ind.setGeometry(target)
            return
        if self.ind_anim is not None:
            self.ind_anim.stop()
        an = QtCore.QPropertyAnimation(self.ind, b"geometry", self)
        an.setDuration(320)
        an.setStartValue(self.ind.geometry())
        an.setEndValue(target)
        an.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
        self.ind_anim = an
        an.start()

    def eventFilter(self, obj, ev):
        t = ev.type()
        if obj is self.rail:
            if t in (QtCore.QEvent.Type.Resize, QtCore.QEvent.Type.Show, QtCore.QEvent.Type.LayoutRequest) \
                    and self.cur is not None:
                QtCore.QTimer.singleShot(0, lambda: self.cur is not None and self.point(self.cur, False))
            return False
        if t == QtCore.QEvent.Type.Enter:
            self._size(obj, self.hover)
        elif t == QtCore.QEvent.Type.Leave:
            self._size(obj, self.base, 260, QtCore.QEasingCurve.Type.OutCubic)
        elif t == QtCore.QEvent.Type.MouseButtonPress:
            self._size(obj, self.base - 3, 90, QtCore.QEasingCurve.Type.OutQuad)
            snd = getattr(qt_gui, "snd", None)
            snd and snd.play("click")
        elif t == QtCore.QEvent.Type.MouseButtonRelease:
            self._size(obj, self.hover if obj.underMouse() else self.base, 260)
        return False

class IconFx(QtCore.QObject):
    """حركة عامة لكل أزرار الأيقونات في البرنامج: تكبر الأيقونة بارتداد ناعم عند مرور الماوس،
        وتنضغط عند النقر ثم ترجع. (أزرار الشريط الجانبي لها NavFx خاص)."""
    SKIP = {"nav", "logoBtn"}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.anims = {}

    def _ok(self, w):
        if not isinstance(w, (QtWidgets.QToolButton, QtWidgets.QPushButton)):
            return False
        if w.objectName() in self.SKIP or w.icon().isNull() or not w.isEnabled():
            return False
        if isinstance(w, QtWidgets.QPushButton) and w.text().strip():
            return False  # زر فيه نص: تكبير الأيقونة يحرّك النص
        if isinstance(w, QtWidgets.QToolButton) and w.toolButtonStyle() != Qt.ToolButtonStyle.ToolButtonIconOnly \
                and w.text().strip():
            return False
        return True

    def _base(self, w):
        b = w.property("_fxBase")
        if not b:
            b = w.iconSize().width()
            w.setProperty("_fxBase", b)
        return int(b)

    def _go(self, w, to, ms, curve):
        key = id(w)
        old = self.anims.get(key)
        if old is not None:
            try:
                old.stop()
            except RuntimeError:
                pass
        an = QtCore.QVariantAnimation(w)
        an.setStartValue(float(w.iconSize().width()))
        an.setEndValue(float(to))
        an.setDuration(ms)
        an.setEasingCurve(curve)

        def step(v, w=w):
            try:
                n = int(round(v))
                w.setIconSize(QtCore.QSize(n, n))
            except RuntimeError:
                pass
        an.valueChanged.connect(step)
        an.finished.connect(lambda k=key: self.anims.pop(k, None))
        self.anims[key] = an
        an.start(QtCore.QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t not in (QtCore.QEvent.Type.Enter, QtCore.QEvent.Type.Leave,
                     QtCore.QEvent.Type.MouseButtonPress, QtCore.QEvent.Type.MouseButtonRelease):
            return False
        try:
            if not self._ok(obj):
                return False
            b = self._base(obj)
            up = max(b + 2, int(round(b * 1.18)))
            if t == QtCore.QEvent.Type.Enter:
                self._go(obj, up, 220, QtCore.QEasingCurve.Type.OutBack)
            elif t == QtCore.QEvent.Type.Leave:
                self._go(obj, b, 260, QtCore.QEasingCurve.Type.OutCubic)
            elif t == QtCore.QEvent.Type.MouseButtonPress:
                self._go(obj, max(8, int(round(b * 0.82))), 90, QtCore.QEasingCurve.Type.OutQuad)
            else:
                self._go(obj, up if obj.underMouse() else b, 300, QtCore.QEasingCurve.Type.OutBack)
        except RuntimeError:
            pass
        return False

class Toast(QtWidgets.QFrame):
    """إشعار منبثق أنيق: أيقونة، عنوان ووصف، أزرار، ويختفي وحده (يتوقف العدّ عند مرور الماوس)."""
    def __init__(self, host, title, body="", tone="ok", actions=(), ms=7000):
        super().__init__(host)
        self.host, self.ms, self.left = host, ms, float(ms)
        self.setObjectName("toast")
        self.setProperty("tone", tone)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedWidth(360)
        h = QtWidgets.QHBoxLayout(self)
        h.setContentsMargins(14, 12, 12, 14)
        h.setSpacing(12)
        ic = QtWidgets.QLabel()
        ic.setFixedSize(34, 34)
        ic.setObjectName("toastIcon")
        ic.setProperty("tone", tone)
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        col = {"ok": colors.get("accent", "#7FE3C9"), "warn": colors.get("warn", "#F2C94C"),
               "bad": colors.get("bad", "#F0A8A8")}.get(tone, colors.get("info", "#C9D6EA"))
        ic.setPixmap(make_icon("check" if tone == "ok" else "bolt", col, 22).pixmap(22, 22))
        h.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
        v = QtWidgets.QVBoxLayout()
        v.setSpacing(3)
        t = QtWidgets.QLabel(title)
        t.setObjectName("toastTitle")
        t.setWordWrap(True)
        v.addWidget(t)
        if body:
            b = QtWidgets.QLabel(body)
            b.setObjectName("toastBody")
            b.setWordWrap(True)
            v.addWidget(b)
        if actions:
            ar = QtWidgets.QHBoxLayout()
            ar.setSpacing(8)
            ar.setContentsMargins(0, 6, 0, 0)
            for i, (txt, cb) in enumerate(actions):
                btn = QtWidgets.QPushButton(txt)
                btn.setObjectName("toastBtnMain" if i == 0 else "toastBtn")
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.clicked.connect(lambda *_, cb=cb: (self.dismiss(), cb()))
                ar.addWidget(btn)
            ar.addStretch(1)
            v.addLayout(ar)
        h.addLayout(v, 1)
        x = QtWidgets.QToolButton()
        x.setObjectName("toastX")
        x.setIcon(make_icon("close", colors.get("muted", "#8E939A"), 14))
        x.setIconSize(QtCore.QSize(12, 12))
        x.setFixedSize(22, 22)
        x.setCursor(Qt.CursorShape.PointingHandCursor)
        x.clicked.connect(lambda *_: self.dismiss())
        h.addWidget(x, 0, Qt.AlignmentFlag.AlignTop)
        self.fx = QtWidgets.QGraphicsOpacityEffect(self)
        self.fx.setOpacity(0.0)
        self.setGraphicsEffect(self.fx)
        self.tm = QtCore.QTimer(self)
        self.tm.setInterval(40)
        self.tm.timeout.connect(self._tick)
        self.closing = False
        self.adjustSize()

    def _tick(self):
        if self.underMouse():
            return
        self.left -= 40
        self.update()
        if self.left <= 0:
            self.dismiss()

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.ms > 0:  # خط العدّ التنازلي أسفل الإشعار
            p = QtGui.QPainter(self)
            p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
            r = max(0.0, self.left / self.ms)
            w = (self.width() - 28) * r
            c = QtGui.QColor(colors.get("accent", "#7FE3C9"))
            c.setAlpha(150)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            p.drawRoundedRect(QtCore.QRectF(self.width() - 14 - w, self.height() - 5, w, 2.5), 1.2, 1.2)

    def show_at(self, pos):
        self.move(pos.x(), pos.y() + 24)
        self.show()
        self.raise_()
        g = QtCore.QParallelAnimationGroup(self)
        a1 = QtCore.QPropertyAnimation(self, b"pos", self)
        a1.setDuration(380)
        a1.setStartValue(QtCore.QPoint(pos.x(), pos.y() + 24))
        a1.setEndValue(pos)
        a1.setEasingCurve(QtCore.QEasingCurve.Type.OutBack)
        a2 = QtCore.QPropertyAnimation(self.fx, b"opacity", self)
        a2.setDuration(260)
        a2.setStartValue(0.0)
        a2.setEndValue(1.0)
        g.addAnimation(a1)
        g.addAnimation(a2)
        g.start(QtCore.QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)
        if self.ms > 0:
            self.tm.start()

    def glide(self, pos):
        a = QtCore.QPropertyAnimation(self, b"pos", self)
        a.setDuration(260)
        a.setEndValue(pos)
        a.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
        a.start(QtCore.QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

    def dismiss(self):
        if self.closing:
            return
        self.closing = True
        self.tm.stop()
        g = QtCore.QParallelAnimationGroup(self)
        a1 = QtCore.QPropertyAnimation(self.fx, b"opacity", self)
        a1.setDuration(200)
        a1.setEndValue(0.0)
        a2 = QtCore.QPropertyAnimation(self, b"pos", self)
        a2.setDuration(220)
        a2.setEndValue(QtCore.QPoint(self.x() - 30, self.y()))
        a2.setEasingCurve(QtCore.QEasingCurve.Type.InCubic)
        g.addAnimation(a1)
        g.addAnimation(a2)

        def done():
            try:
                self.hide()
                self.deleteLater()
                getattr(self.host.window(), "_toast_layout", lambda: None)()
            except RuntimeError:
                pass
        g.finished.connect(done)
        g.start(QtCore.QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

class PctRing(QtWidgets.QWidget):
    """حلقة نسبة التعريب: تمتلئ بحركة ناعمة عند فتح صفحة اللعبة، والنسبة في وسطها."""
    def __init__(self, pct, size=64, tone="ok"):
        super().__init__()
        self.pct, self.tone = max(0.0, min(100.0, float(pct))), tone
        self.v = 0.0
        self.setFixedSize(size, size)
        an = QtCore.QVariantAnimation(self)
        an.setStartValue(0.0)
        an.setEndValue(self.pct)
        an.setDuration(900)
        an.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
        an.valueChanged.connect(self._st)

        def _go():
            try:
                an.start()
            except RuntimeError:  # أُغلقت صفحة اللعبة قبل بدء الحركة (تنقّل سريع)
                pass
        QtCore.QTimer.singleShot(120, _go)
        self._an = an

    def _st(self, v):
        try:
            self.v = float(v)
            self.update()
        except RuntimeError:
            pass

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        m = 5.0
        rc = QtCore.QRectF(self.rect()).adjusted(m, m, -m, -m)
        pen = QtGui.QPen(QtGui.QColor(colors.get("panel3", "#303032")), 6.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawEllipse(rc)
        col = QtGui.QColor(colors.get("accent" if self.tone in ("ok", "info") else "warn", "#7FE3C9"))
        if self.v > 0.2:
            g = QtGui.QConicalGradient(rc.center(), 90)
            g.setColorAt(0, QtGui.QColor(colors.get("accent2", "#9BEBD6")) if self.tone in ("ok", "info") else col)
            g.setColorAt(1, col)
            pen = QtGui.QPen(QtGui.QBrush(g), 6.0)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawArc(rc, 90 * 16, int(-360 * 16 * self.v / 100.0))
        p.setPen(QtGui.QColor(colors.get("text", "#EDEDEF")))
        f = p.font()
        f.setBold(True)
        f.setPixelSize(max(11, int(self.height() * 0.24)))
        p.setFont(f)
        p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter), "%d%%" % int(round(self.v)))

class RecentRow(QtWidgets.QWidget):
    """صف «كمّل اللعب»: آخر الألعاب التي لُعبت ببطاقات أعرض من بقية المكتبة."""
    def __init__(self, tiles, avail):
        super().__init__()
        self.tiles, self.avail = tiles, avail
        self.lay = QtWidgets.QHBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(TileGrid.GAP)
        for t in tiles:
            self.lay.addWidget(t, 0, Qt.AlignmentFlag.AlignTop)
        self.lay.addStretch(1)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Preferred)
        self._w = 0
        QtCore.QTimer.singleShot(0, self.relayout)

    def relayout(self):
        try:
            a = int(self.avail())
        except Exception:  # noqa
            a = self.width()
        if a < 100:
            return
        n = 3 if a >= 760 else 2
        w = min(560, (a - TileGrid.GAP * (n - 1)) // n)
        if w == self._w:
            return
        self._w = w
        for i, t in enumerate(self.tiles):
            t.setVisible(i < n)
            if i < n:
                t.set_width(w)
                if getattr(t, "ago_pill", None) is not None:
                    t.ago_pill.move(12, t.art.height() - t.ago_pill.height() - 12)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.relayout()

class UiSound:
    """أصوات خفيفة للواجهة (نقرة ناعمة ونغمة اكتمال) تُولَّد برمجياً، وتُقفل من الإعدادات."""
    def __init__(self):
        self.fx = {}
        try:
            from PySide6.QtMultimedia import QSoundEffect
        except Exception:  # noqa
            return
        import math
        import struct
        import wave
        d = os.path.join(CACHE_DIR, "sounds")
        os.makedirs(d, exist_ok=True)

        def make(name, notes, dur, vol):
            path = os.path.join(d, name + ".wav")
            if not os.path.isfile(path):
                sr = 44100
                n = int(sr * dur)
                with wave.open(path, "wb") as w:
                    w.setnchannels(1)
                    w.setsampwidth(2)
                    w.setframerate(sr)
                    fr = bytearray()
                    for i in range(n):
                        t = i / sr
                        v = 0.0
                        for k, (f, st) in enumerate(notes):
                            if t >= st:
                                tt = t - st
                                env = min(1.0, tt * 400) * math.exp(-tt * (9 if dur > 0.1 else 60))
                                v += math.sin(2 * math.pi * f * tt) * env * (0.8 ** k)
                        fr += struct.pack("<h", int(max(-1, min(1, v * 0.45)) * 32767))
                    w.writeframes(bytes(fr))
            e = QSoundEffect()
            e.setSource(QtCore.QUrl.fromLocalFile(path))
            e.setVolume(vol)
            self.fx[name] = e
        try:
            make("click", [(1900, 0.0)], 0.04, 0.12)
            make("chime", [(880, 0.0), (1318.5, 0.09), (1760, 0.18)], 0.75, 0.30)
            make("nav", [(1480, 0.0)], 0.03, 0.07)              # تنقّل التحديد بيد التحكم
            make("open", [(1175, 0.0), (1760, 0.035)], 0.09, 0.10)  # اختيار / فتح
            make("back", [(1175, 0.0), (784, 0.035)], 0.09, 0.09)   # رجوع
            make("key", [(2350, 0.0)], 0.025, 0.06)             # مفتاح في لوحة المفاتيح
        except Exception:  # noqa
            self.fx = {}

    def play(self, name):
        if cfg.get("ui_sounds", True) is False:
            return
        e = self.fx.get(name)
        if e is not None:
            try:
                e.play()
            except Exception:  # noqa
                pass

class CompareSlider(QtWidgets.QWidget):
    """«قبل / بعد»: صندوق حوار فيه النص الأصلي يساراً والمعرّب يميناً، وفاصل تسحبه بالماوس لتقارن."""
    def __init__(self, samples):
        super().__init__()
        self.samples = samples
        self.i = 0
        self.split = 1.0
        self.drag = False
        self.setMinimumHeight(150)
        self.setCursor(Qt.CursorShape.SizeHorCursor)
        self.setMouseTracking(True)
        self._an = QtCore.QVariantAnimation(self)
        self._an.setEasingCurve(QtCore.QEasingCurve.Type.InOutCubic)
        self._an.valueChanged.connect(self._st)
        QtCore.QTimer.singleShot(500, lambda: self.sweep())

    def _st(self, v):
        try:
            self.split = float(v)
            self.update()
        except RuntimeError:
            pass

    def sweep(self):
        try:
            self._an.stop()
            self._an.setDuration(1100)
            self._an.setStartValue(1.0)
            self._an.setEndValue(0.5)
            self._an.start()
        except RuntimeError:  # أُغلقت الصفحة قبل الحركة
            pass

    def next_sample(self):
        if self.samples:
            self.i = (self.i + 1) % len(self.samples)
            self.sweep()

    def mousePressEvent(self, e):
        self._an.stop()
        self.drag = True
        self.mouseMoveEvent(e)

    def mouseMoveEvent(self, e):
        if self.drag:
            x = e.position().x()
            self.split = max(0.0, min(1.0, x / max(1, self.width())))
            self.update()

    def mouseReleaseEvent(self, e):
        self.drag = False

    def paintEvent(self, e):
        if not self.samples:
            return
        src, dst = self.samples[self.i]
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        r = QtCore.QRectF(self.rect()).adjusted(1, 1, -1, -1)
        path = QtGui.QPainterPath()
        path.addRoundedRect(r, 14, 14)
        p.setClipPath(path)
        x = r.left() + r.width() * self.split
        inner = r.adjusted(16, 30, -16, -14)
        f = p.font()
        f.setPixelSize(13)
        p.setFont(f)
        # الأصل (يسار الفاصل)
        p.save()
        p.setClipRect(QtCore.QRectF(r.left(), r.top(), x - r.left(), r.height()), Qt.ClipOperation.IntersectClip)
        p.fillRect(r, QtGui.QColor(20, 22, 30))
        p.setPen(QtGui.QColor(225, 228, 235))
        opt = QtGui.QTextOption(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        opt.setWrapMode(QtGui.QTextOption.WrapMode.WordWrap)
        opt.setTextDirection(Qt.LayoutDirection.LeftToRight)
        p.drawText(inner, src, opt)
        self._chip(p, QtCore.QPointF(r.left() + 12, r.top() + 8), "قبل", QtGui.QColor(255, 255, 255, 40))
        p.restore()
        # المعرّب (يمين الفاصل)
        p.save()
        p.setClipRect(QtCore.QRectF(x, r.top(), r.right() - x, r.height()), Qt.ClipOperation.IntersectClip)
        acc = QtGui.QColor(colors.get("accent", "#7FE3C9"))
        bg = QtGui.QColor(24, 30, 32)
        p.fillRect(r, bg)
        g = QtGui.QLinearGradient(r.topRight(), r.bottomLeft())
        a1 = QtGui.QColor(acc)
        a1.setAlpha(38)
        a2 = QtGui.QColor(acc)
        a2.setAlpha(0)
        g.setColorAt(0, a1)
        g.setColorAt(1, a2)
        p.fillRect(r, g)
        p.setPen(QtGui.QColor(240, 242, 245))
        opt2 = QtGui.QTextOption(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        opt2.setWrapMode(QtGui.QTextOption.WrapMode.WordWrap)
        opt2.setTextDirection(Qt.LayoutDirection.RightToLeft)
        f2 = p.font()
        f2.setPixelSize(14)
        p.setFont(f2)
        p.drawText(inner, dst, opt2)
        ca = QtGui.QColor(acc)
        ca.setAlpha(70)
        self._chip(p, QtCore.QPointF(r.right() - 12, r.top() + 8), "بعد", ca, right=True)
        p.restore()
        p.setClipping(False)
        # الفاصل ومقبضه
        pen = QtGui.QPen(QtGui.QColor(255, 255, 255, 220), 2)
        p.setPen(pen)
        p.drawLine(QtCore.QPointF(x, r.top()), QtCore.QPointF(x, r.bottom()))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QtGui.QColor(255, 255, 255))
        c = QtCore.QPointF(x, r.center().y())
        p.drawEllipse(c, 11, 11)
        p.setPen(QtGui.QPen(QtGui.QColor(30, 30, 34), 1.8))
        for d_ in (-1, 1):
            p.drawLine(QtCore.QPointF(c.x() + d_ * 3, c.y() - 4), QtCore.QPointF(c.x() + d_ * 6.5, c.y()))
            p.drawLine(QtCore.QPointF(c.x() + d_ * 6.5, c.y()), QtCore.QPointF(c.x() + d_ * 3, c.y() + 4))
        p.setPen(QtGui.QPen(QtGui.QColor(255, 255, 255, 30), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r, 14, 14)

    def _chip(self, p, pt, text, bg, right=False):
        f = p.font()
        f.setPixelSize(11)
        f.setBold(True)
        p.setFont(f)
        w = QtGui.QFontMetricsF(f).horizontalAdvance(text) + 16
        rc = QtCore.QRectF(pt.x() - w if right else pt.x(), pt.y(), w, 18)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(rc, 9, 9)
        p.setPen(QtGui.QColor(255, 255, 255))
        p.drawText(rc, int(Qt.AlignmentFlag.AlignCenter), text)

