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
        self.mem0, self.manual, self.flagged, self.refused, self.terms = {}, {}, set(), set(), set()
        self.softened = set()  # أخف من الأصل ولم تُصحَّح وحدها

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

    def is_edited(self, s):
        """عدّلها المستخدم بيده: الآن (تختلف عمّا فُتح) أو من قبل (محفوظة يدوية)."""
        return s in self.manual or (self.mem.get(s) or "") != (self.mem0.get(s) or "")

    def needs_look(self, s):
        return s in self.flagged or s in self.refused or s in self.softened or self.state(s) == 2

    def badge(self, s):
        """(النص، اللون): سبب واحد لكل صف، الأهم أولاً. الجملة العادية بلا شارة."""
        if s in self.flagged:
            return "أبلغت عنها", "warn"
        if self.state(s) == 2:
            return "تحتاج نظرة", "muted"
        if s in self.refused:  # بقيت بترجمتها السابقة، وقد تكون مخففة
            return AI_REFUSED, "warn"
        if s in self.softened:
            return "أخف من الأصل", "warn"
        if self.state(s) == 0:
            return "لم تُترجم", "faint"
        if self.is_edited(s):
            return "عُدّلت", "ok"
        if s.strip().lower() in self.terms:
            return "في المسرد", "accent"
        return "", "faint"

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
            return self.badge(s)[0]
        if role == Qt.ItemDataRole.EditRole and c == 2:
            return self.mem.get(s, "")
        if role == Qt.ItemDataRole.ToolTipRole and c in (1, 2):
            return s if c == 1 else self.mem.get(s, "")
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
        """(الكل، تحتاج نظرة، عدّلتها، لم تُترجم)"""
        return (len(self.rows), sum(map(self.needs_look, self.rows)), sum(map(self.is_edited, self.rows)),
                sum(1 for s in self.rows if not self.mem.get(s)))


class HairDelegate(QtWidgets.QStyledItemDelegate):
    """صفوف جدول المسرد: خط رفيع بينها بدل الشبكة."""
    def paint(self, p, opt, idx):
        super().paint(p, opt, idx)
        p.fillRect(QtCore.QRect(opt.rect.left(), opt.rect.bottom(), opt.rect.width(), 1), _qc("border", "#242424"))


class ReviewDelegate(QtWidgets.QStyledItemDelegate):
    """صف المراجعة: الترجمة، ثم الأصل خافتاً، ثم الشارة. الصف المختار مستطيل واحد بزوايا مدوّرة على كل الأعمدة."""
    def paint(self, p, opt, idx):
        p.save()
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        c, r = idx.column(), QtCore.QRectF(opt.rect)
        view = opt.widget
        if opt.state & QtWidgets.QStyle.StateFlag.State_Selected and view is not None:
            full = QtCore.QRectF(0.5, r.top() + 0.5, view.viewport().width() - 1, r.height() - 1)
            p.setClipRect(r)
            p.setPen(QtGui.QPen(_qc("wait", "#3A3E47"), 1))
            p.setBrush(_qc("panel", "#1C1D1F"))
            p.drawRoundedRect(full, 12, 12)
            p.setClipping(False)
        box = r.adjusted(16, 0, -16, 0).toRect()
        f = QtGui.QFont(opt.font)
        big = BIGMODE["on"]
        v_ = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute
        if c == 3:
            txt, tone = idx.model().sourceModel().badge(idx.data(Qt.ItemDataRole.UserRole))
            if txt:
                f.setPixelSize(15 if big else 12)
                p.setFont(f)
                w = QtGui.QFontMetrics(f).horizontalAdvance(txt)
                if tone != "faint":
                    pr = QtCore.QRectF(box.left(), r.center().y() - 13, w + 20, 26)
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(_qc("panel2", "#242527"))
                    p.drawRoundedRect(pr, 13, 13)
                    box.adjust(10, 0, 0, 0)
                p.setPen(_qc(tone, "#727272"))
                p.drawText(box, int(Qt.AlignmentFlag.AlignLeft | v_), txt)
        else:
            f.setPixelSize((19 if c == 2 else 17) if big else 15 if c == 2 else 14)
            p.setFont(f)
            p.setPen(_qc("text" if c == 2 else "muted", "#EBEBEB"))
            t = QtGui.QFontMetrics(f).elidedText(str(idx.data() or ""), Qt.TextElideMode.ElideRight, box.width())
            p.setLayoutDirection(Qt.LayoutDirection.RightToLeft if c == 2 else Qt.LayoutDirection.LeftToRight)
            p.drawText(box, int((Qt.AlignmentFlag.AlignRight if c == 2 else Qt.AlignmentFlag.AlignLeft) | v_), t)
        p.restore()


class FilterModel(QtCore.QSortFilterProxyModel):
    def __init__(self):
        super().__init__()
        self.text, self.mode = "", "all"

    def set(self, text=None, mode=None):
        if text is not None:
            self.text = text.lower()
        if mode is not None:
            self.mode = mode
        self.invalidateFilter()

    def filterAcceptsRow(self, r, parent):
        m = self.sourceModel()
        s = m.rows[r]
        if not {"look": m.needs_look, "edited": m.is_edited, "none": lambda s: not m.mem.get(s),
                "done": lambda s: bool(m.mem.get(s))}.get(self.mode, lambda s: True)(s):
            return False
        if self.text:
            return self.text in s.lower() or self.text in m.mem.get(s, "").lower()
        return True

# ---------------------------------------------------------------
def card():
    f = QtWidgets.QFrame()
    f.setObjectName("card")
    return f

def rtl_text(t):
    """جملة عربية أولها اسم إنجليزي («Steam جاهز.»): علامة اتجاه في أولها. بلاها يقلب QLabel ترتيبها ونقطتها ويضعها يساراً."""
    s = re.sub(r"<[^>]*>|&\w+;", "", t or "")
    m = re.search(r"[^\W\d_]", s)
    return "\u200f" + t if m and m.group() < "\u0590" and re.search(r"[\u0600-\u06FF]", s) and "\u200f" not in s[:m.start()] else t

class TextLabel(QtWidgets.QLabel):
    """QLabel للنص العربي: اتجاهه صحيح ولو بدأ باسم إنجليزي، وكلما تغيّر نصه."""
    def __init__(self, text="", parent=None):
        super().__init__(rtl_text(text), parent)

    def setText(self, text):
        super().setText(rtl_text(text))

    def text(self):
        t = super().text()
        return t[1:] if t[:1] == "\u200f" and rtl_text(t[1:]) == t else t  # بلا العلامة التي أضفناها

def label(text, name=None, wrap=False):
    lb = TextLabel(text)
    if name:
        lb.setObjectName(name)
    lb.setWordWrap(wrap)
    return lb

def ar_label(text, name=None, wrap=False):
    """نص عربي يُحاذى يميناً ويُقرأ من اليمين حتى لو بدأ بكلمة لاتينية («Google أثناء اللعب»)."""
    lb = label("\u200f" + text, name, wrap)
    lb.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute)
    return lb


class ElideLabel(QtWidgets.QLabel):
    """سطر واحد يُختصر بـ «…» بدل أن يفرض عرضه على الصفحة (اسم لعبة طويل كان يمدّ صفحة التخزين خارج النافذة)."""

    def __init__(self, text="", name=None):
        super().__init__(text)
        if name:
            self.setObjectName(name)
        self._full = text
        self.setToolTip(text)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(10)

    def setText(self, text):
        self._full = text
        self.setToolTip(text)
        super().setText(text)

    def minimumSizeHint(self):
        return QtCore.QSize(10, super().minimumSizeHint().height())

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        r = self.contentsRect()
        t = self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideRight, r.width())
        p.setPen(self.palette().color(QtGui.QPalette.ColorRole.WindowText))
        p.drawText(r, int(self.alignment() | Qt.AlignmentFlag.AlignVCenter), t)
        p.end()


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

def set_off(w, why, off):
    """يخفي عنصراً لسبب ويظهره حين تزول أسبابه كلها (بلا حساب، لا يطابق البحث…): سبب لا يلغي سبباً آخر."""
    if not hasattr(w, "off_why"):
        w.off_why = set()
    (w.off_why.add if off else w.off_why.discard)(why)
    w.setVisible(not w.off_why)


def set_tone(w, tone=None):
    """لون نص من لغة التصميم: ok / bad / warn / accent / muted، أو None للون العادي. يتبع المظهر الفاتح والداكن."""
    t = tone or ""
    if (w.property("tone") or "") != t:
        w.setProperty("tone", t)
        repolish(w)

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
            top = int(h * 0.42)
        f.setPixelSize(max(13, w // 11))
        f.setWeight(QtGui.QFont.Weight.DemiBold)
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
    "users": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6"/>'
             '<path d="M16 4.8a3.5 3.5 0 0 1 0 6.4"/><path d="M18 14.6c2.1.8 3.5 2.7 3.5 5.4"/>',
    "chev_l": '<path d="M15 5l-7 7 7 7"/>',  # سهما المعرض: رسم لا حرف (‹ › تقلبهما الواجهة العربية)
    "chev_r": '<path d="M9 5l7 7-7 7"/>',
    "chev_u": '<path d="M5 15l7-7 7 7"/>',
    "chev_d": '<path d="M5 9l7 7 7-7"/>',
    "power": '<path d="M12 3v9"/><path d="M6.4 6.6a8 8 0 1 0 11.2 0"/>',
    "library": '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/>'
               '<rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
    "translate": '<path d="M4 5h9M8.5 3v2M6 5c0 4 3 7 6 8M11 5c0 4-3 7-6 8"/><path d="M13 21l4-9 4 9M14.5 18h5"/>',
    "book": '<path d="M4 4h6a3 3 0 0 1 3 3v13a2 2 0 0 0-2-2H4z"/><path d="M20 4h-6a3 3 0 0 0-3 3v13a2 2 0 0 1 2-2h7z"/>',
    "settings": '<path d="M10.3 4.3c.4-1.8 2.9-1.8 3.4 0a1.7 1.7 0 0 0 2.6 1.1c1.5-.9 3.3.8 2.4 2.4a1.7 1.7 0 0 0 1 2.5c1.8.4 1.8 2.9 0 3.4a1.7 1.7 0 0 0-1 2.6c.9 1.5-.8 3.3-2.4 2.4a1.7 1.7 0 0 0-2.6 1c-.4 1.8-2.9 1.8-3.4 0a1.7 1.7 0 0 0-2.6-1c-1.5.9-3.3-.8-2.4-2.4a1.7 1.7 0 0 0-1-2.6c-1.8-.4-1.8-2.9 0-3.4a1.7 1.7 0 0 0 1-2.5c-.9-1.6.8-3.3 2.4-2.4c1 .6 2.3.1 2.6-1.1z"/><circle cx="12" cy="12" r="3"/>',  # ترس (Tabler، MIT)
    "theme": '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
    "ops": '<path d="M12 3v11M7.5 9.5L12 14l4.5-4.5"/><path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"/>',
    "next": '<path d="M15 5l-7 7 7 7"/>',
    "download": '<path d="M12 4v11"/><path d="M7 10.5l5 5 5-5"/><path d="M5 20h14"/>',
    "back": '<path d="M9 5l7 7-7 7"/>',
    "play": '<path d="M8 5.5v13l10.5-6.5z" fill="{c}"/>',
    "stop": '<rect x="7" y="7" width="10" height="10" rx="2" fill="{c}"/>',
    "trash": '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
    "viewCover": '<rect x="3" y="4" width="5" height="16" rx="1.2"/><rect x="9.5" y="4" width="5" height="16" rx="1.2"/>'
                 '<rect x="16" y="4" width="5" height="16" rx="1.2"/>',
    "viewWide": '<rect x="3" y="4" width="18" height="7" rx="1.5"/><rect x="3" y="13.5" width="18" height="7" rx="1.5"/>',
    "viewList": '<path d="M3 6h11M3 12h11M3 18h11"/><rect x="17" y="4" width="4" height="4" rx="1"/>'
                '<rect x="17" y="10" width="4" height="4" rx="1"/><rect x="17" y="16" width="4" height="4" rx="1"/>',
    "viewMini": "".join('<rect x="%s" y="%s" width="4.4" height="4.4" rx="1"/>' % (x_, y_)
                        for x_ in (3, 9.8, 16.6) for y_ in (3, 9.8, 16.6)),
    "dots": '<circle cx="12" cy="5" r="1.4"/><circle cx="12" cy="12" r="1.4"/><circle cx="12" cy="19" r="1.4"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "panel_open": '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M15 4v16M9 10l-2 2 2 2"/>',
    "panel_close": '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M15 4v16M7 10l2 2-2 2"/>',
    "filter": '<path d="M4 6h16M7 12h10M10 18h4"/>',
    "copy": '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M15 9V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2h3"/>',
    "swap": '<path d="M4 8h15m-4-4 4 4-4 4M20 16H5m4 4-4-4 4-4"/>',
    "refresh": '<path d="M20 11a8 8 0 0 0-14.5-4.5L4 8M4 4v4h4M4 13a8 8 0 0 0 14.5 4.5L20 16M20 20v-4h-4"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
    "file": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/>',
    "radar": '<path d="M12 12l6-6"/><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4.5"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.6 2.6L16 9.5"/>',
    "disk": '<rect x="3" y="6" width="18" height="12" rx="3"/><path d="M3 13h18"/><circle cx="17" cy="15.5" r=".6"/>',
    "monitor": '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><circle cx="12" cy="7.8" r=".6"/>',
    "bolt": '<path d="M13 3L5 13h6l-1 8 8-10h-6z"/>',
    "chart": '<path d="M5 20V11M10 20V5M15 20v-7M20 20v-4"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "list": '<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="4.5" cy="18" r="1"/>',
    "square": '<rect x="6.5" y="6.5" width="11" height="11" rx="2.5"/>',
    "store": '<path d="M5 8h14l-1.2 12.2a1 1 0 0 1-1 .8H7.2a1 1 0 0 1-1-.8z"/><path d="M9 10V7a3 3 0 0 1 6 0v3"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
}
ICON_SVG.update({  # أيقونات بأسلوب واحد (Tabler، MIT) بدل الرموز التعبيرية والأيقونات المكررة
    "screen": '<path d="M4 8V6a2 2 0 0 1 2-2h2M16 4h2a2 2 0 0 1 2 2v2M20 16v2a2 2 0 0 1-2 2h-2M8 20H6a2 2 0 0 1-2-2v-2"/>'
              '<path d="M8 10h8M8 14h5"/>',
    "lang_off": ICON_SVG["translate"] + '<path d="M3 3l18 18"/>',
    "shield_check": '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
    "share": '<circle cx="18" cy="5" r="2.5"/><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="19" r="2.5"/>'
             '<path d="M8.2 10.8l7.6-4.4M8.2 13.2l7.6 4.4"/>',
    "bug": '<path d="M9 9V7a3 3 0 0 1 6 0v2"/><rect x="7" y="9" width="10" height="11" rx="5"/>'
           '<path d="M3 13h4M17 13h4M4 7l3 3M20 7l-3 3M4 19l3-2M20 19l-3-2M12 13v4"/>',
    "youtube": '<rect x="3" y="5" width="18" height="14" rx="4"/><path d="M10 9v6l5-3z" fill="{c}"/>',
    "palette": '<path d="M12 21a9 9 0 1 1 9-9c0 1.7-1.3 3-3 3h-1.8a1.7 1.7 0 0 0-1.2 2.9 1.7 1.7 0 0 1-1.2 2.9z"/>'
               '<circle cx="7.5" cy="10.5" r="1"/><circle cx="12" cy="7.5" r="1"/><circle cx="16.5" cy="10.5" r="1"/>',
    "sparkle": '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 17v4M17 19h4"/>',
    "lock": '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    "home": '<path d="M4 11l8-7 8 7"/><path d="M6 10v10h12V10"/><path d="M10 20v-5h4v5"/>',
    "gamepad": '<rect x="2" y="7" width="20" height="10" rx="5"/><path d="M7 10v4M5 12h4M15 11h.01M18 13h.01"/>',
    "history": '<path d="M12 8v4l3 2"/><path d="M3.05 11a9 9 0 1 1 .5 4M3 5v6h6"/>',
    "image": '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="1.5"/><path d="M21 16l-5-5-9 8"/>',
    "flag": '<path d="M5 21V4M5 4h11l-2 4 2 4H5"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "app_window": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M7 6.5h.01M10 6.5h.01"/>',
    "pencil": '<path d="M4 20h4L19 9a2.8 2.8 0 0 0-4-4L4 16z"/><path d="M13.5 6.5l4 4"/>',
    "wand": '<path d="M6 21L21 6l-3-3L3 18z"/><path d="M15 6l3 3M9 3v2M7 4h4M19 13v2M18 14h2"/>',
    "upload": '<path d="M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/><path d="M7 9l5-5 5 5M12 4v12"/>',
    "undo": '<path d="M9 14L4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>',
    "link": '<path d="M9 15l6-6"/><path d="M11 6l.5-.5a4.2 4.2 0 0 1 6 6l-.5.5M13 18l-.4.5a4.3 4.3 0 0 1-6-6l.4-.5"/>',
    "broom": '<path d="M14 3l-4 8"/><path d="M6 13h8l3 8H3z"/><path d="M8 17l-1 4M12 17v4"/>',
    "target": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r=".5"/>',
    "glass": '<path d="M8 3h8l-.5 7a3.5 3.5 0 0 1-7 0z"/><path d="M12 13.5V20M8 21h8"/>',
    "wrench": '<path d="M7 10h3V7L6.5 3.5a6 6 0 0 1 8 8l6 6a2 2 0 0 1-3 3l-6-6a6 6 0 0 1-8-8z"/>',
    "puzzle": '<path d="M4 8h4.5a2 2 0 1 1 4 0H17v4.5a2 2 0 1 1 0 4V20H4z"/>',
    "alert": '<path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17v.5"/>',
    "help": '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1 1-1 1.7M12 17v.5"/>',
    "package": '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5M16 5.3l-8 4.5"/>',
    "arrow_up": '<path d="M12 19V5M6 11l6-6 6 6"/>',
    "arrow_down": '<path d="M12 5v14M6 13l6 6 6-6"/>',
    "type": '<path d="M4 7V5h16v2M10 19h4M12 5v14"/>',
    "activity": '<path d="M3 12h4l3 8 4-16 3 8h4"/>',
    "flask": '<path d="M9 3h6M10 3v6L4.5 18a2 2 0 0 0 1.7 3h11.6a2 2 0 0 0 1.7-3L14 9V3"/><path d="M7.5 15h9"/>',
    "archive": '<rect x="3" y="4" width="18" height="4" rx="1"/><path d="M5 8v10a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8M10 12h4"/>',
    "pause": '<rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/>',
    "ban": '<circle cx="12" cy="12" r="9"/><path d="M5.7 5.7l12.6 12.6"/>',
    "save": '<path d="M6 4h10l4 4v10a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2"/><circle cx="12" cy="14" r="2"/><path d="M14 4v4H8"/>',
})

# رموز تعبيرية كانت في بداية عناصر القوائم ← أيقونة مرسومة بأسلوب البرنامج (MenuIconizer)
EMOJI_ICON = {"🗑": "trash", "🌐": "translate", "↩": "undo", "🖼": "image", "📂": "folder", "📁": "folder",
              "✨": "sparkle", "▶": "play", "📤": "upload", "📥": "ops", "🔄": "refresh", "🔁": "history",
              "🔗": "link", "🧹": "broom", "✏": "pencil", "🚩": "flag", "⏸": "pause", "🪄": "wand",
              "🖥": "screen", "⛔": "ban", "🎨": "palette", "🎯": "target", "🎮": "gamepad", "⚡": "bolt",
              "🍷": "glass", "🛠": "wrench", "📦": "package", "⬆": "arrow_up", "🔤": "type", "🩺": "activity",
              "🧪": "flask", "🗜": "archive", "📄": "file", "🔍": "search", "🃏": "image", "💾": "save",
              "＋": "plus", "➕": "plus", "🌍": "share", "🧩": "puzzle", "🔧": "wrench", "⬇": "ops"}


def iconize_menu(menu):
    """يستبدل الرمز التعبيري في أول نص كل عنصر بأيقونة مرسومة بلون النص (مرة لكل عنصر)."""
    try:
        col = colors.get("text", "#E8EAF0")
        for a in menu.actions():
            if a.isSeparator() or a.property("_iconized"):
                continue
            a.setProperty("_iconized", True)
            t = a.text()
            head, _, rest = t.partition(" ")
            name = EMOJI_ICON.get(head.replace("\ufe0f", ""))
            if name and rest.strip() and a.icon().isNull():
                a.setText(rest.strip())
                a.setIcon(make_icon(name, col, 18))
    except RuntimeError:
        pass


class MenuIconizer(QtCore.QObject):
    """كل قائمة (⋮ والقوائم الفرعية والسياقية) تُعرض بأيقونات مرسومة بدل الرموز التعبيرية."""
    def eventFilter(self, obj, ev):
        if ev.type() == QtCore.QEvent.Type.Show and isinstance(obj, QtWidgets.QMenu):
            iconize_menu(obj)
            obj.setToolTipsVisible(True)  # شرح العنصر (setToolTip) كان لا يظهر في القوائم
        return False

DS_BOX_ICON = {"Information": ("info", "accent"), "Warning": ("alert", "warn"), "Critical": ("alert", "bad"),
               "Question": ("help", "accent")}
DS_BTN_TEXT = {"OK": "موافق", "&OK": "موافق", "Cancel": "إلغاء", "&Cancel": "إلغاء", "Yes": "نعم", "&Yes": "نعم",
               "No": "لا", "&No": "لا", "Close": "إغلاق", "&Close": "إغلاق", "Save": "حفظ", "&Save": "حفظ",
               "Open": "فتح", "&Open": "فتح", "Apply": "تطبيق", "&Apply": "تطبيق", "Retry": "أعد المحاولة",
               "&Retry": "أعد المحاولة", "Discard": "تجاهل", "&Discard": "تجاهل",
               # ترجمة Qt العربية نفسها بألفاظ غير ألفاظ البرنامج: «ألغِ» و«حسنًا» بجانب «إلغاء» و«موافق» في بقية النوافذ
               "حسنًا": "موافق", "حسناً": "موافق", "ألغِ": "إلغاء", "إلغاء الأمر": "إلغاء"}


def polish_dialog(d):
    """كل نافذة ورسالة بشكل واحد حين تظهر: اتجاه عربي، الفعل الأساسي ذهبي وما عداه هادئ، أزرار النظام بالعربية،
    وأيقونة الرسالة مرسومة بلون المظهر. مكان واحد لمئات المواضع التي تفتح QMessageBox أو QDialogButtonBox."""
    try:
        if d.property("_ds"):
            return
        d.setProperty("_ds", True)
        d.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        BB = QtWidgets.QDialogButtonBox.ButtonRole
        primary_roles = (BB.AcceptRole, BB.YesRole, BB.ApplyRole)
        for bb in d.findChildren(QtWidgets.QDialogButtonBox):
            done = False
            for b in bb.buttons():
                if b.text() in DS_BTN_TEXT:
                    b.setText(DS_BTN_TEXT[b.text()])
                if b.objectName() and not b.objectName().startswith("qt_"):
                    continue  # زر له شكله المقصود (خطر مثلاً)
                role = bb.buttonRole(b)
                name = "dangerPill" if role == BB.DestructiveRole else \
                    "accent" if role in primary_roles and not done else "quiet" if role not in primary_roles else "pillBtn"
                done = done or name == "accent"
                b.setObjectName(name)
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                repolish(b)
        for lb in d.findChildren(QtWidgets.QLabel):  # نصوص QMessageBox ليست TextLabel
            if type(lb) is QtWidgets.QLabel and rtl_text(lb.text()) != lb.text():
                lb.setText(rtl_text(lb.text()))
        if isinstance(d, QtWidgets.QMessageBox):
            ic = DS_BOX_ICON.get(d.icon().name)
            if ic:
                d.setIconPixmap(make_icon(ic[0], colors.get(ic[1], "#EBEBEB"), 36).pixmap(36, 36))
                d.setProperty("ds_icon", ic[0])
    except RuntimeError:
        pass


class DialogPolisher(QtCore.QObject):
    def eventFilter(self, obj, ev):
        if ev.type() == QtCore.QEvent.Type.Show and isinstance(obj, QtWidgets.QDialog):
            polish_dialog(obj)
        return False

def switch_only(c):
    """مفتاح تشغيل بلا نص بجانبه. على الماك يوسّع Qt مكان المربع لهوامش مربعات النظام، فيخرج مفتاحنا 7 بكسل عن طرف
    صفه ويُقصّ: التخطيط يأخذ حدوده الحقيقية."""
    c.setProperty("bare", True)
    c.setAttribute(Qt.WidgetAttribute.WA_LayoutUsesWidgetRect)

def make_icon(name, color="#C9CDD6", size=24):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 24 24" fill="none" '
           'stroke="%s" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">%s</svg>'
           % (size, size, color, ICON_SVG.get(name, "").replace("{c}", color)))
    pm = QtGui.QPixmap()
    try:
        pm.loadFromData(svg.encode("utf-8"), "SVG")
    except Exception:  # noqa
        return QtGui.QIcon()
    return QtGui.QIcon(pm) if not pm.isNull() else QtGui.QIcon()

# شعارات المنصات الرسمية (مسارات Simple Icons، رخصة CC0) — تُرسم بلون واحد مثل GameHub
BRAND_SVG = {
    "windows": "M3 3h8.5v8.5H3zM12.5 3H21v8.5h-8.5zM3 12.5h8.5V21H3zM12.5 12.5H21V21h-8.5z",
    "mac": "M12.152 6.896c-.948 0-2.415-1.078-3.96-1.04-2.04.027-3.91 1.183-4.961 3.014-2.117 3.675-.546 9.103 1.519 12.09 1.013 1.454 2.208 3.09 3.792 3.039 1.52-.065 2.09-.987 3.935-.987 1.831 0 2.35.987 3.96.948 1.637-.026 2.676-1.48 3.676-2.948 1.156-1.688 1.636-3.325 1.662-3.415-.039-.013-3.182-1.221-3.22-4.857-.026-3.04 2.48-4.494 2.597-4.559-1.429-2.09-3.623-2.324-4.39-2.376-2-.156-3.675 1.09-4.61 1.09zM15.53 3.83c.843-1.012 1.4-2.427 1.245-3.83-1.207.052-2.662.805-3.532 1.818-.78.896-1.454 2.338-1.273 3.714 1.338.104 2.715-.688 3.559-1.701",
    "linux": "M12.504 0c-.155 0-.315.008-.48.021-4.226.333-3.105 4.807-3.17 6.298-.076 1.092-.3 1.953-1.05 3.02-.885 1.051-2.127 2.75-2.716 4.521-.278.832-.41 1.684-.287 2.489a.424.424 0 00-.11.135c-.26.268-.45.6-.663.839-.199.199-.485.267-.797.4-.313.136-.658.269-.864.68-.09.189-.136.394-.132.602 0 .199.027.4.055.536.058.399.116.728.04.97-.249.68-.28 1.145-.106 1.484.174.334.535.47.94.601.81.2 1.91.135 2.774.6.926.466 1.866.67 2.616.47.526-.116.97-.464 1.208-.946.587-.003 1.23-.269 2.26-.334.699-.058 1.574.267 2.577.2.025.134.063.198.114.333l.003.003c.391.778 1.113 1.132 1.884 1.071.771-.06 1.592-.536 2.257-1.306.631-.765 1.683-1.084 2.378-1.503.348-.199.629-.469.649-.853.023-.4-.2-.811-.714-1.376v-.097l-.003-.003c-.17-.2-.25-.535-.338-.926-.085-.401-.182-.786-.492-1.046h-.003c-.059-.054-.123-.067-.188-.135a.357.357 0 00-.19-.064c.431-1.278.264-2.55-.173-3.694-.533-1.41-1.465-2.638-2.175-3.483-.796-1.005-1.576-1.957-1.56-3.368.026-2.152.236-6.133-3.544-6.139zm.529 3.405h.013c.213 0 .396.062.584.198.19.135.33.332.438.533.105.259.158.459.166.724 0-.02.006-.04.006-.06v.105a.086.086 0 01-.004-.021l-.004-.024a1.807 1.807 0 01-.15.706.953.953 0 01-.213.335.71.71 0 00-.088-.042c-.104-.045-.198-.064-.284-.133a1.312 1.312 0 00-.22-.066c.05-.06.146-.133.183-.198.053-.128.082-.264.088-.402v-.02a1.21 1.21 0 00-.061-.4c-.045-.134-.101-.2-.183-.333-.084-.066-.167-.132-.267-.132h-.016c-.093 0-.176.03-.262.132a.8.8 0 00-.205.334 1.18 1.18 0 00-.09.4v.019c.002.089.008.179.02.267-.193-.067-.438-.135-.607-.202a1.635 1.635 0 01-.018-.2v-.02a1.772 1.772 0 01.15-.768c.082-.22.232-.406.43-.533a.985.985 0 01.594-.2zm-2.962.059h.036c.142 0 .27.048.399.135.146.129.264.288.344.465.09.199.14.4.153.667v.004c.007.134.006.2-.002.266v.08c-.03.007-.056.018-.083.024-.152.055-.274.135-.393.2.012-.09.013-.18.003-.267v-.015c-.012-.133-.04-.2-.082-.333a.613.613 0 00-.166-.267.248.248 0 00-.183-.064h-.021c-.071.006-.13.04-.186.132a.552.552 0 00-.12.27.944.944 0 00-.023.33v.015c.012.135.037.2.08.334.046.134.098.2.166.268.01.009.02.018.034.024-.07.057-.117.07-.176.136a.304.304 0 01-.131.068 2.62 2.62 0 01-.275-.402 1.772 1.772 0 01-.155-.667 1.759 1.759 0 01.08-.668 1.43 1.43 0 01.283-.535c.128-.133.26-.2.418-.2zm1.37 1.706c.332 0 .733.065 1.216.399.293.2.523.269 1.052.468h.003c.255.136.405.266.478.399v-.131a.571.571 0 01.016.47c-.123.31-.516.643-1.063.842v.002c-.268.135-.501.333-.775.465-.276.135-.588.292-1.012.267a1.139 1.139 0 01-.448-.067 3.566 3.566 0 01-.322-.198c-.195-.135-.363-.332-.612-.465v-.005h-.005c-.4-.246-.616-.512-.686-.71-.07-.268-.005-.47.193-.6.224-.135.38-.271.483-.336.104-.074.143-.102.176-.131h.002v-.003c.169-.202.436-.47.839-.601.139-.036.294-.065.466-.065zm2.8 2.142c.358 1.417 1.196 3.475 1.735 4.473.286.534.855 1.659 1.102 3.024.156-.005.33.018.513.064.646-1.671-.546-3.467-1.089-3.966-.22-.2-.232-.335-.123-.335.59.534 1.365 1.572 1.646 2.757.13.535.16 1.104.021 1.67.067.028.135.06.205.067 1.032.534 1.413.938 1.23 1.537v-.043c-.06-.003-.12 0-.18 0h-.016c.151-.467-.182-.825-1.065-1.224-.915-.4-1.646-.336-1.77.465-.008.043-.013.066-.018.135-.068.023-.139.053-.209.064-.43.268-.662.669-.793 1.187-.13.533-.17 1.156-.205 1.869v.003c-.02.334-.17.838-.319 1.35-1.5 1.072-3.58 1.538-5.348.334a2.645 2.645 0 00-.402-.533 1.45 1.45 0 00-.275-.333c.182 0 .338-.03.465-.067a.615.615 0 00.314-.334c.108-.267 0-.697-.345-1.163-.345-.467-.931-.995-1.788-1.521-.63-.4-.986-.87-1.15-1.396-.165-.534-.143-1.085-.015-1.645.245-1.07.873-2.11 1.274-2.763.107-.065.037.135-.408.974-.396.751-1.14 2.497-.122 3.854a8.123 8.123 0 01.647-2.876c.564-1.278 1.743-3.504 1.836-5.268.048.036.217.135.289.202.218.133.38.333.59.465.21.201.477.335.876.335.039.003.075.006.11.006.412 0 .73-.134.997-.268.29-.134.52-.334.74-.4h.005c.467-.135.835-.402 1.044-.7zm2.185 8.958c.037.6.343 1.245.882 1.377.588.134 1.434-.333 1.791-.765l.211-.01c.315-.007.577.01.847.268l.003.003c.208.199.305.53.391.876.085.4.154.78.409 1.066.486.527.645.906.636 1.14l.003-.007v.018l-.003-.012c-.015.262-.185.396-.498.595-.63.401-1.746.712-2.457 1.57-.618.737-1.37 1.14-2.036 1.191-.664.053-1.237-.2-1.574-.898l-.005-.003c-.21-.4-.12-1.025.056-1.69.176-.668.428-1.344.463-1.897.037-.714.076-1.335.195-1.814.12-.465.308-.797.641-.984l.045-.022zm-10.814.049h.01c.053 0 .105.005.157.014.376.055.706.333 1.023.752l.91 1.664.003.003c.243.533.754 1.064 1.189 1.637.434.598.77 1.131.729 1.57v.006c-.057.744-.48 1.148-1.125 1.294-.645.135-1.52.002-2.395-.464-.968-.536-2.118-.469-2.857-.602-.369-.066-.61-.2-.723-.4-.11-.2-.113-.602.123-1.23v-.004l.002-.003c.117-.334.03-.752-.027-1.118-.055-.401-.083-.71.043-.94.16-.334.396-.4.69-.533.294-.135.64-.202.915-.47h.002v-.002c.256-.268.445-.601.668-.838.19-.201.38-.336.663-.336zm7.159-9.074c-.435.201-.945.535-1.488.535-.542 0-.97-.267-1.28-.466-.154-.134-.28-.268-.373-.335-.164-.134-.144-.333-.074-.333.109.016.129.134.199.2.096.066.215.2.36.333.292.2.68.467 1.167.467.485 0 1.053-.267 1.398-.466.195-.135.445-.334.648-.467.156-.136.149-.267.279-.267.128.016.034.134-.147.332a8.097 8.097 0 01-.69.468zm-1.082-1.583V5.64c-.006-.02.013-.042.029-.05.074-.043.18-.027.26.004.063 0 .16.067.15.135-.006.049-.085.066-.135.066-.055 0-.092-.043-.141-.068-.052-.018-.146-.008-.163-.065zm-.551 0c-.02.058-.113.049-.166.066-.047.025-.086.068-.14.068-.05 0-.13-.02-.136-.068-.01-.066.088-.133.15-.133.08-.031.184-.047.259-.005.019.009.036.03.03.05v.02h.003z",
    "steam": "M11.979 0C5.678 0 .511 4.86.022 11.037l6.432 2.658c.545-.371 1.203-.59 1.912-.59.063 0 .125.004.188.006l2.861-4.142V8.91c0-2.495 2.028-4.524 4.524-4.524 2.494 0 4.524 2.031 4.524 4.527s-2.03 4.525-4.524 4.525h-.105l-4.076 2.911c0 .052.004.105.004.159 0 1.875-1.515 3.396-3.39 3.396-1.635 0-3.016-1.173-3.331-2.727L.436 15.27C1.862 20.307 6.486 24 11.979 24c6.627 0 11.999-5.373 11.999-12S18.605 0 11.979 0zM7.54 18.21l-1.473-.61c.262.543.714.999 1.314 1.25 1.297.539 2.793-.076 3.332-1.375.263-.63.264-1.319.005-1.949s-.75-1.121-1.377-1.383c-.624-.26-1.29-.249-1.878-.03l1.523.63c.956.4 1.409 1.5 1.009 2.455-.397.957-1.497 1.41-2.454 1.012H7.54zm11.415-9.303c0-1.662-1.353-3.015-3.015-3.015-1.665 0-3.015 1.353-3.015 3.015 0 1.665 1.35 3.015 3.015 3.015 1.663 0 3.015-1.35 3.015-3.015zm-5.273-.005c0-1.252 1.013-2.266 2.265-2.266 1.249 0 2.266 1.014 2.266 2.266 0 1.251-1.017 2.265-2.266 2.265-1.253 0-2.265-1.014-2.265-2.265z",
    "epic": "M3.537 0C2.165 0 1.66.506 1.66 1.879V18.44a4.262 4.262 0 00.02.433c.031.3.037.59.316.92.027.033.311.245.311.245.153.075.258.13.43.2l8.335 3.491c.433.199.614.276.928.27h.002c.314.006.495-.071.928-.27l8.335-3.492c.172-.07.277-.124.43-.2 0 0 .284-.211.311-.243.28-.33.285-.621.316-.92a4.261 4.261 0 00.02-.434V1.879c0-1.373-.506-1.88-1.878-1.88zm13.366 3.11h.68c1.138 0 1.688.553 1.688 1.696v1.88h-1.374v-1.8c0-.369-.17-.54-.523-.54h-.235c-.367 0-.537.17-.537.539v5.81c0 .369.17.54.537.54h.262c.353 0 .523-.171.523-.54V8.619h1.373v2.143c0 1.144-.562 1.71-1.7 1.71h-.694c-1.138 0-1.7-.566-1.7-1.71V4.82c0-1.144.562-1.709 1.7-1.709zm-12.186.08h3.114v1.274H6.117v2.603h1.648v1.275H6.117v2.774h1.74v1.275h-3.14zm3.816 0h2.198c1.138 0 1.7.564 1.7 1.708v2.445c0 1.144-.562 1.71-1.7 1.71h-.799v3.338h-1.4zm4.53 0h1.4v9.201h-1.4zm-3.13 1.235v3.392h.575c.354 0 .523-.171.523-.54V4.965c0-.368-.17-.54-.523-.54zm-3.74 10.147a1.708 1.708 0 01.591.108 1.745 1.745 0 01.49.299l-.452.546a1.247 1.247 0 00-.308-.195.91.91 0 00-.363-.068.658.658 0 00-.28.06.703.703 0 00-.224.163.783.783 0 00-.151.243.799.799 0 00-.056.299v.008a.852.852 0 00.056.31.7.7 0 00.157.245.736.736 0 00.238.16.774.774 0 00.303.058.79.79 0 00.445-.116v-.339h-.548v-.565H7.37v1.255a2.019 2.019 0 01-.524.307 1.789 1.789 0 01-.683.123 1.642 1.642 0 01-.602-.107 1.46 1.46 0 01-.478-.3 1.371 1.371 0 01-.318-.455 1.438 1.438 0 01-.115-.58v-.008a1.426 1.426 0 01.113-.57 1.449 1.449 0 01.312-.46 1.418 1.418 0 01.474-.309 1.58 1.58 0 01.598-.111 1.708 1.708 0 01.045 0zm11.963.008a2.006 2.006 0 01.612.094 1.61 1.61 0 01.507.277l-.386.546a1.562 1.562 0 00-.39-.205 1.178 1.178 0 00-.388-.07.347.347 0 00-.208.052.154.154 0 00-.07.127v.008a.158.158 0 00.022.084.198.198 0 00.076.066.831.831 0 00.147.06c.062.02.14.04.236.061a3.389 3.389 0 01.43.122 1.292 1.292 0 01.328.17.678.678 0 01.207.24.739.739 0 01.071.337v.008a.865.865 0 01-.081.382.82.82 0 01-.229.285 1.032 1.032 0 01-.353.18 1.606 1.606 0 01-.46.061 2.16 2.16 0 01-.71-.116 1.718 1.718 0 01-.593-.346l.43-.514c.277.223.578.335.9.335a.457.457 0 00.236-.05.157.157 0 00.082-.142v-.008a.15.15 0 00-.02-.077.204.204 0 00-.073-.066.753.753 0 00-.143-.062 2.45 2.45 0 00-.233-.062 5.036 5.036 0 01-.413-.113 1.26 1.26 0 01-.331-.16.72.72 0 01-.222-.243.73.73 0 01-.082-.36v-.008a.863.863 0 01.074-.359.794.794 0 01.214-.283 1.007 1.007 0 01.34-.185 1.423 1.423 0 01.448-.066 2.006 2.006 0 01.025 0zm-9.358.025h.742l1.183 2.81h-.825l-.203-.499H8.623l-.198.498h-.81zm2.197.02h.814l.663 1.08.663-1.08h.814v2.79h-.766v-1.602l-.711 1.091h-.016l-.707-1.083v1.593h-.754zm3.469 0h2.235v.658h-1.473v.422h1.334v.61h-1.334v.442h1.493v.658h-2.255zm-5.3.897l-.315.793h.624zm-1.145 5.19h8.014l-4.09 1.348z",
    "gog": "M7.15 15.24H4.36a.4.4 0 0 0-.4.4v2c0 .21.18.4.4.4h2.8v1.32h-3.5c-.56 0-1.02-.46-1.02-1.03v-3.39c0-.56.46-1.02 1.03-1.02h3.48v1.32zM8.16 11.54c0 .58-.47 1.05-1.05 1.05H2.63v-1.35h3.78a.4.4 0 0 0 .4-.4V6.39a.4.4 0 0 0-.4-.4H4.39a.4.4 0 0 0-.41.4v2.02c0 .23.18.4.4.4H6v1.35H3.68c-.58 0-1.05-.46-1.05-1.04V5.68c0-.57.47-1.04 1.05-1.04H7.1c.58 0 1.05.47 1.05 1.04v5.86zM21.36 19.36h-1.32v-4.12h-.93a.4.4 0 0 0-.4.4v3.72h-1.33v-4.12h-.93a.4.4 0 0 0-.4.4v3.72h-1.33v-4.42c0-.56.46-1.02 1.03-1.02h5.61v5.44zM21.37 11.54c0 .58-.47 1.05-1.05 1.05h-4.48v-1.35h3.78a.4.4 0 0 0 .4-.4V6.39a.4.4 0 0 0-.4-.4h-2.03a.4.4 0 0 0-.4.4v2.02c0 .23.18.4.4.4h1.62v1.35H16.9c-.58 0-1.05-.46-1.05-1.04V5.68c0-.57.47-1.04 1.05-1.04h3.43c.58 0 1.05.47 1.05 1.04v5.86zM13.72 4.64h-3.44c-.58 0-1.04.47-1.04 1.04v3.44c0 .58.46 1.04 1.04 1.04h3.44c.57 0 1.04-.46 1.04-1.04V5.68c0-.57-.47-1.04-1.04-1.04m-.3 1.75v2.02a.4.4 0 0 1-.4.4h-2.03a.4.4 0 0 1-.4-.4V6.4c0-.22.17-.4.4-.4H13c.23 0 .4.18.4.4zM12.63 13.92H9.24c-.57 0-1.03.46-1.03 1.02v3.39c0 .57.46 1.03 1.03 1.03h3.39c.57 0 1.03-.46 1.03-1.03v-3.39c0-.56-.46-1.02-1.03-1.02m-.3 1.72v2a.4.4 0 0 1-.4.4v-.01H9.94a.4.4 0 0 1-.4-.4v-1.99c0-.22.18-.4.4-.4h2c.22 0 .4.18.4.4zM23.49 1.1a1.74 1.74 0 0 0-1.24-.52H1.75A1.74 1.74 0 0 0 0 2.33v19.34a1.74 1.74 0 0 0 1.75 1.75h20.5A1.74 1.74 0 0 0 24 21.67V2.33c0-.48-.2-.92-.51-1.24m0 20.58a1.23 1.23 0 0 1-1.24 1.24H1.75A1.23 1.23 0 0 1 .5 21.67V2.33a1.23 1.23 0 0 1 1.24-1.24h20.5a1.24 1.24 0 0 1 1.24 1.24v19.34z",
    "itch": "M3.13 1.338C2.08 1.96.02 4.328 0 4.95v1.03c0 1.303 1.22 2.45 2.325 2.45 1.33 0 2.436-1.102 2.436-2.41 0 1.308 1.07 2.41 2.4 2.41 1.328 0 2.362-1.102 2.362-2.41 0 1.308 1.137 2.41 2.466 2.41h.024c1.33 0 2.466-1.102 2.466-2.41 0 1.308 1.034 2.41 2.363 2.41 1.33 0 2.4-1.102 2.4-2.41 0 1.308 1.106 2.41 2.435 2.41C22.78 8.43 24 7.282 24 5.98V4.95c-.02-.62-2.082-2.99-3.13-3.612-3.253-.114-5.508-.134-8.87-.133-3.362 0-7.945.053-8.87.133zm6.376 6.477a2.74 2.74 0 0 1-.468.602c-.5.49-1.19.795-1.947.795a2.786 2.786 0 0 1-1.95-.795c-.182-.178-.32-.37-.446-.59-.127.222-.303.412-.486.59a2.788 2.788 0 0 1-1.95.795c-.092 0-.187-.025-.264-.052-.107 1.113-.152 2.176-.168 2.95v.005l-.006 1.167c.02 2.334-.23 7.564 1.03 8.85 1.952.454 5.545.662 9.15.663 3.605 0 7.198-.21 9.15-.664 1.26-1.284 1.01-6.514 1.03-8.848l-.006-1.167v-.004c-.016-.775-.06-1.838-.168-2.95-.077.026-.172.052-.263.052a2.788 2.788 0 0 1-1.95-.795c-.184-.178-.36-.368-.486-.59-.127.22-.265.412-.447.59a2.786 2.786 0 0 1-1.95.794c-.76 0-1.446-.303-1.948-.793a2.74 2.74 0 0 1-.468-.602 2.738 2.738 0 0 1-.463.602 2.787 2.787 0 0 1-1.95.794h-.16a2.787 2.787 0 0 1-1.95-.793 2.738 2.738 0 0 1-.464-.602zm-2.004 2.59v.002c.795.002 1.5 0 2.373.953.687-.072 1.406-.108 2.125-.107.72 0 1.438.035 2.125.107.873-.953 1.578-.95 2.372-.953.376 0 1.876 0 2.92 2.934l1.123 4.028c.832 2.995-.266 3.068-1.636 3.07-2.03-.075-3.156-1.55-3.156-3.025-1.124.184-2.436.276-3.748.277-1.312 0-2.624-.093-3.748-.277 0 1.475-1.125 2.95-3.156 3.026-1.37-.004-2.468-.077-1.636-3.072l1.122-4.027c1.045-2.934 2.545-2.934 2.92-2.934zM12 12.714c-.002.002-2.14 1.964-2.523 2.662l1.4-.056v1.22c0 .056.56.033 1.123.007.562.026 1.124.05 1.124-.008v-1.22l1.4.055C14.138 14.677 12 12.713 12 12.713z",
    "amazon": "M3.8457 11.1425c.09-.303.082-.685.082-1.078V7.2513c0-.135.033-.52-.02-.6-.054-.08-.26-.062-.404-.062-.412 0-.595-.057-.632.336l-.016.01c-.323-.247-.63-.482-1.223-.47l-.197.015a1.875 1.875 0 0 0-.3361.082 1.622 1.622 0 0 0-.886.89 3.0171 3.0171 0 0 0-.171.607 1.967 1.967 0 0 0-.031.62c.03.195.012.365.05.535.145.609.43 1.083.955 1.31a1.665 1.665 0 0 0 .917.114 1.73 1.73 0 0 0 .59-.22l.223-.164h.005a1.857 1.857 0 0 1-.01.556c-.091.526-.246.704-.771.797a1.483 1.483 0 0 1-.446.011l-.435-.057-.638-.154a.14.14 0 0 0-.103.088 3.3121 3.3121 0 0 0 .02.6431c.073.122.31.17.457.218.494.157 1.292.233 1.828.047.613-.211 1-.624 1.192-1.261zm-1.09-3.0421v1.445a1.255 1.255 0 0 1-.356.176c-.872.274-1.2021-.34-1.2021-1.144a2.087 2.087 0 0 1 .093-.731c.077-.198.195-.371.39-.45.068-.03.152-.022.227-.053a1.745 1.745 0 0 1 .642.1l.193.09c.047.083.014.438.014.567zm3.509 2.756a2.114 2.114 0 0 0 .689-.265l.2741-.202c.07.092.043.231.134.301.092.07.798.096.865 0 .068-.095.037-.302.037-.446v-1.848c0-.36.027-.763-.057-1.046-.197-.667-.76-.896-1.632-.887l-.466.03a5.1102 5.1102 0 0 0-.788.172c-.112.039-.283.068-.33.17-.045.104-.036.647.026.69.093.063.536-.083.66-.11.357-.077 1.173-.156 1.372.1.144.184.12.544.116.876-.082.02-.224-.035-.31-.052l-.394-.041a1.483 1.483 0 0 0-.435.015c-.676.116-1.154.373-1.31 1-.243.963.592 1.746 1.549 1.544Zm-.197-1.786c.098-.058.22-.042.342-.09.276 0 .509.043.7401.053.043.093.013.563.01.705-.196.261-.988.521-1.257.15-.194-.275-.064-.684.165-.818Zm3.1752 1.318c0 .144-.018.287.072.342.05.03.172.016.247.016.173 0 .765.036.83-.047.082-.103.035-.645.035-.834v-2.261a1.594 1.594 0 0 1 .503-.187c.279-.065.648-.066.787.12.123.164.104.457.104.745v1.565c0 .213-.048.807.072.881.074.045.412.016.528.016.117 0 .457.028.53-.026.097-.074.056-.6.056-.788q0-1.164.005-2.331c.04-.065.202-.092.28-.12.3421-.12.8751-.2 1.0411.135.082.173.057.488.057.742v1.552c0 .185-.041.687.036.788.046.059.151.047.254.047.155 0 .77.027.84-.026.102-.078.061-.39.061-.565v-1.61c0-.68.053-1.298-.247-1.685-.537-.7-1.953-.325-2.472.12h-.02c-.199-.334-.54-.522-1.081-.514l-.218.016a2.49 2.49 0 0 0-.435.098 3.3441 3.3441 0 0 0-.5231.247l-.254.156c-.092-.111-.036-.292-.165-.368-.05-.03-.714-.038-.807-.015a.165.165 0 0 0-.088.057c-.055.082-.027.625-.027.782zm7.9362.175c.51.32 1.426.389 2.15.208.182-.045.5371-.11.6001-.259a3.9771 3.9771 0 0 0 .01-.622.15.15 0 0 0-.066-.077c-.065-.028-.165.02-.228.036l-.534.098a1.95 1.95 0 0 1-.59.022 3.2441 3.2441 0 0 1-.412-.058c-.406-.123-.675-.425-.68-.943.097-.043.413-.01.544-.01h1.32c.19 0 .493.04.61-.047.155-.116.144-.894.093-1.144-.17-.85-.682-1.318-1.71-1.3l-.124.005-.373.05c-.4.102-.746.287-.968.566a2.117 2.117 0 0 0-.3061.494c-.203.482-.259 1.353-.087 1.93.138.46.381.818.751 1.049zm.305-2.682c.093-.268.247-.463.518-.55l.232-.044c.615-.005.784.313.777.928-.083.038-.35.01-.467.01h-1.117c-.034-.086.03-.27.057-.347zm6.3982 1.087c-.247-.428-.784-.595-1.264-.792-.227-.094-.6-.172-.653-.435-.113-.564 1.045-.4 1.388-.316.096.023.317.11.378.03s.032-.27.032-.393c0-.101.013-.23-.027-.295-.059-.1-.215-.128-.336-.165a3.0161 3.0161 0 0 0-.964-.14l-.296.022a2.396 2.396 0 0 0-.538.144 1.223 1.223 0 0 0-.659.642c-.184.455-.01 1.058.265 1.28.33.266.777.417 1.2.59.215.088.458.138.504.394.122.697-1.196.444-1.59.342-.083-.022-.343-.11-.413-.072-.094.053-.057.317-.057.46 0 .083-.012.2.021.254.1.165.645.269.886.317.956.19 1.806-.134 2.113-.736.154-.291.182-.834.01-1.133zm-3.357 4.0871-.18.01a3.0931 3.0931 0 0 0-.5241.058 3.6181 3.6181 0 0 0-1.114.39c-.083.05-.412.211-.352.361.047.12.524.02.678.01.305-.02.454-.047.742-.046h.528a2.958 2.958 0 0 1 .472.03.702.702 0 0 1 .284.136c.12.103.098.452.057.616a11.4804 11.4804 0 0 1-.476 1.5541c-.034.082-.3.602-.005.54.133-.03.404-.33.487-.43.412-.528.672-1.134.865-1.896.045-.178.147-.874.046-1.036-.165-.269-1.037-.306-1.508-.297zm-.6431 1.483-.472.207-.78.2951c-.697.27-1.47.446-2.2451.638l-.907.17-1.067.14-.342.026c-.136.03-.297.012-.4501.036a6.8722 6.8722 0 0 1-1.02.042l-.772.005-.555-.02-.357-.02c-.082-.017-.18-.006-.27-.022l-1.0821-.119c-.32-.06-.665-.082-.97-.165l-.253-.042-.9411-.21c-.673-.21-1.341-.375-1.97-.617-.696-.27-1.4241-.564-2.0401-.928l-.61-.352c-.112-.066-.202-.164-.38-.164-.131.065-.171.15-.081.305a1.049 1.049 0 0 0 .238.233l.28.26c.404.32.81.65 1.248.937.38.247.783.457 1.18.69l.597.284c.34.15.694.305 1.05.445l.9181.305c.495.165 1.033.248 1.566.38l1.1241.163.362.027.612.046h.222a2.504 2.504 0 0 0 .653.006l.233-.006.285-.005.9741-.077c.437-.098.897-.083 1.31-.208l.954-.232a16.0985 16.0985 0 0 0 1.6731-.586 11.8764 11.8764 0 0 0 1.9471-1.036c.211-.142.51-.247.565-.544.047-.25-.21-.347-.427-.287z",
    "deck": "M8.999 0v4.309c4.242 0 7.694 3.45 7.694 7.691s-3.452 7.691-7.694 7.691V24c6.617 0 12-5.383 12-12s-5.383-12-12-12Zm0 6.011c-3.313 0-6 2.687-5.998 6a5.999 5.999 0 1 0 5.998-6z",
}
BRAND_KIND = {"windows": "windows", "win": "windows", "mac": "mac", "macos": "mac", "linux": "linux",
              "steam": "steam", "epic": "epic", "gog": "gog", "itch": "itch", "itch.io": "itch", "deck": "deck",
              "epic games": "epic", "amazon": "amazon", "amazon games": "amazon"}


def brand_icon(kind, color="#E8EAF0", size=20):
    """الشعار الرسمي (Steam / Epic / GOG / itch.io / Steam Deck / Windows / macOS / Linux) كأيقونة، أو أيقونة عامة إن لم يوجد."""
    d = BRAND_SVG.get(BRAND_KIND.get(str(kind or "").strip().lower(), ""))
    if not d:
        return make_icon("globe", color, size)
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 24 24">'
           '<path fill="%s" d="%s"/></svg>' % (size * 2, size * 2, color, d))
    pm = QtGui.QPixmap()
    try:
        pm.loadFromData(svg.encode("utf-8"), "SVG")
        pm.setDevicePixelRatio(2.0)  # حادّ على شاشات Retina
    except Exception:  # noqa
        return make_icon("globe", color, size)
    return QtGui.QIcon(pm) if not pm.isNull() else make_icon("globe", color, size)


def brand_row_icon(kinds, color, size=18, gap=10):
    """شعارات عدة منصات في أيقونة واحدة (زر الحسابات في رأس المكتبة). يعيد (الأيقونة، حجمها)."""
    w = len(kinds) * size + max(0, len(kinds) - 1) * gap
    pm = QtGui.QPixmap(max(1, w) * 2, size * 2)
    pm.setDevicePixelRatio(2.0)
    pm.fill(Qt.GlobalColor.transparent)
    p = QtGui.QPainter(pm)
    for i, k in enumerate(reversed(kinds)):  # الأولى في بداية السطر العربي
        p.drawPixmap(QtCore.QRectF(i * (size + gap), 0, size, size), brand_icon(k, color, size).pixmap(size * 2, size * 2),
                     QtCore.QRectF())
    p.end()
    return QtGui.QIcon(pm), QtCore.QSize(w, size)


def brand_chip(text, kind=None):
    """رقاقة باسم المنصة وشعارها الرسمي (مثل «Steam» في لوحة معلومات GameHub)؛ بلا شعار إن لم تكن منصة معروفة."""
    d = BRAND_KIND.get(str(kind or text or "").strip().lower())
    if not d:
        return label(text, "chipOut")
    w = QtWidgets.QToolButton()
    w.setObjectName("chipBrand")
    w.setText(text)
    w.setIcon(brand_icon(d, colors["muted"], 14))
    w.setIconSize(QtCore.QSize(14, 14))
    w.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    w.setLayoutDirection(Qt.LayoutDirection.LeftToRight)  # الشعار يسار الاسم اللاتيني
    w.setText(" " + text)
    w.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    return w


def pill(text, tone=None):
    lb = TextLabel(text)
    lb.setObjectName("pill")
    if tone:
        lb.setProperty("tone", tone)
    return lb

def _qc(k, d):
    try:
        return QtGui.QColor(colors.get(k, d))
    except Exception:  # noqa
        return QtGui.QColor(d)

class ProgressLine(QtWidgets.QProgressBar):
    """خط التقدّم الرفيع، العنصر المميز في كل الشاشات: يمتلئ من بداية السطر (اليمين بالعربية).
        ذهبي أثناء التعريب، أخضر عند الاكتمال، رمادي في الانتظار (set_waiting)، وشريحة منزلقة حين لا يُعرف العدد."""
    def __init__(self, h=2):
        super().__init__()
        self.setTextVisible(False)
        self.setFixedHeight(h)
        self._shown = 0.0   # النسبة المعروضة (تلحق بالحقيقية بنعومة)
        self._phase = 0.0
        self._waiting = False
        self._tm = QtCore.QTimer(self)
        self._tm.setInterval(16)
        self._tm.timeout.connect(self._tick)

    def ratio(self):
        mx, mn = self.maximum(), self.minimum()
        if mx <= mn:
            return None
        return max(0.0, min(1.0, (self.value() - mn) / float(mx - mn)))

    def set_waiting(self, on):
        self._waiting = bool(on)
        self.update()

    def color(self):
        if self._waiting:
            return _qc("wait", "#3A3E47")
        return _qc("ok", "#8CCB9B") if (self.ratio() or 0) >= 1.0 else _qc("accent", "#E0BC72")

    def setRange(self, a, b):
        super().setRange(a, b)
        self._kick()

    def setValue(self, v):
        super().setValue(v)
        self._kick()

    def _kick(self):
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
            if self._shown == r:  # لحق بالحقيقي: لا مؤقّت يعمل بلا حركة
                self._tm.stop()
        if not self.isVisible():
            self._tm.stop()
        self.update()

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        rc = QtCore.QRectF(self.rect())
        rad = rc.height() / 2
        path = QtGui.QPainterPath()
        path.addRoundedRect(rc, rad, rad)
        p.setClipPath(path)
        p.fillRect(rc, _qc("track", "#2E3139"))
        col = self.color()
        if self.ratio() is None:
            w = rc.width() * 0.28
            x = rc.left() + (rc.width() + w) * self._phase - w
            p.fillRect(QtCore.QRectF(x, rc.top(), w, rc.height()), col)
            return
        w = rc.width() * self._shown
        if w > 0:
            rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(QtCore.QRectF(rc.right() - w if rtl else rc.left(), rc.top(), w, rc.height()), rad, rad)

class Switch(QtWidgets.QCheckBox):
    """مفتاح تشغيل: المقبض ينزلق واللون يتدرج عند التبديل."""
    def __init__(self):
        super().__init__()
        self.t, self.kbd = 0.0, False
        self.an = QtCore.QVariantAnimation(self)
        self.an.setDuration(DS_MOTION["fast"])
        self.an.setEasingCurve(QtCore.QEasingCurve.Type.OutQuart)
        self.an.valueChanged.connect(self._step)
        self.toggled.connect(self._go)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _step(self, v):
        self.t = float(v)
        self.update()

    def _go(self, on):
        self.an.stop()
        if not self.isVisible():
            self._step(1.0 if on else 0.0)
            return
        self.an.setStartValue(self.t)
        self.an.setEndValue(1.0 if on else 0.0)
        self.an.start()

    def sizeHint(self):
        return QtCore.QSize(52, 32) if BIGMODE["on"] else QtCore.QSize(42, 26)

    minimumSizeHint = sizeHint

    def focusInEvent(self, ev):  # إطار التركيز للوحة المفاتيح فقط
        self.kbd = ev.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason)
        super().focusInEvent(ev)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, ev):
        w, h = (48, 28) if BIGMODE["on"] else (38, 22)
        r = QtCore.QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

        def mix(a, b):
            a, b = QtGui.QColor(a), QtGui.QColor(b)
            return QtGui.QColor(*(round(x + (y - x) * self.t) for x, y in
                                  zip((a.red(), a.green(), a.blue()), (b.red(), b.green(), b.blue()))))
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.45)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(mix(colors["sw_off"], colors["accent"]))
        p.drawRoundedRect(r, h / 2, h / 2)
        k = h - 6
        run = w - 6 - k
        x = 3 + run * (1 - self.t if self.isRightToLeft() else self.t)
        p.setBrush(mix(colors["sw_knob"], colors["on_accent"]))
        p.drawEllipse(QtCore.QRectF(r.x() + x, r.y() + 3, k, k))
        if self.kbd and self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QtGui.QPen(QtGui.QColor(colors["accent"]), 1.5))
            p.drawRoundedRect(QtCore.QRectF(self.rect()).adjusted(1, 1, -1, -1), h / 2 + 2, h / 2 + 2)
        p.end()


class SlidePill(QtWidgets.QFrame):
    """خلفية القسم المختار في قائمة: تنزلق من القسم السابق إلى الجديد بدل أن تقفز."""
    def __init__(self, host, buttons):
        super().__init__(host)
        self.setObjectName("slidePill")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.buttons = buttons
        self.an = QtCore.QPropertyAnimation(self, b"geometry", self)
        self.an.setDuration(DS_MOTION["base"])
        self.an.setEasingCurve(QtCore.QEasingCurve.Type.OutQuart)
        for b in buttons:
            b.installEventFilter(self)
            b.toggled.connect(lambda on, b=b: on and self.to(b))
        self.lower()
        QtCore.QTimer.singleShot(0, self.snap)

    def target(self):
        return next((b for b in self.buttons if b.isChecked() and not b.isHidden()), None)

    def snap(self):
        try:
            b = self.target()
            self.setVisible(b is not None)
            if b is not None and self.an.state() != QtCore.QAbstractAnimation.State.Running:
                self.setGeometry(b.geometry())
            elif b is not None:
                self.an.setEndValue(b.geometry())
        except RuntimeError:
            pass

    def to(self, b):
        if not self.isVisible() or not b.isVisible():
            self.snap()
            return
        self.an.stop()
        self.an.setStartValue(self.geometry())
        self.an.setEndValue(b.geometry())
        self.an.start()

    def eventFilter(self, obj, ev):
        if ev.type() in (QtCore.QEvent.Type.Move, QtCore.QEvent.Type.Resize, QtCore.QEvent.Type.Show,
                         QtCore.QEvent.Type.Hide):
            QtCore.QTimer.singleShot(0, self.snap)
        return False


class NavFx(QtCore.QObject):
    """حركة أيقونات الشريط الجانبي: تكبر قليلاً بارتداد عند التمرير وتنضغط عند النقر."""
    def __init__(self, rail, base=19, hover=21):
        super().__init__(rail)
        self.base, self.hover = base, hover
        self.anims = {}

    def add(self, b):
        b.installEventFilter(self)
        b.setIconSize(QtCore.QSize(self.base, self.base))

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

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QtCore.QEvent.Type.Enter:
            self._size(obj, self.hover)
        elif t == QtCore.QEvent.Type.Leave:
            self._size(obj, self.base, 260, QtCore.QEasingCurve.Type.OutQuart)
        elif t == QtCore.QEvent.Type.MouseButtonPress:
            self._size(obj, self.base - 3, 90, QtCore.QEasingCurve.Type.OutQuad)
            snd = getattr(qt_gui, "snd", None)
            snd and snd.play("click")
        elif t == QtCore.QEvent.Type.MouseButtonRelease:
            self._size(obj, self.hover if obj.underMouse() else self.base, 260)
        return False

def blur_pixmap(pm, w, h, k=14):
    """ضباب سريع لأي لقطة (مصغّرة بالبكسل ثم مكبّرة بنعومة) بحجم منطقي w×h، صحيح على شاشات Retina."""
    img = pm.toImage() if isinstance(pm, QtGui.QPixmap) else pm
    small = img.scaled(max(1, w // k), max(1, h // k), Qt.AspectRatioMode.IgnoreAspectRatio,
                       Qt.TransformationMode.SmoothTransformation)
    small.setDevicePixelRatio(1.0)
    mid = small.scaled(max(2, w // 4), max(2, h // 4), Qt.AspectRatioMode.IgnoreAspectRatio,
                       Qt.TransformationMode.SmoothTransformation)
    big = mid.scaled(max(1, w), max(1, h), Qt.AspectRatioMode.IgnoreAspectRatio,
                     Qt.TransformationMode.SmoothTransformation)
    big.setDevicePixelRatio(1.0)
    return QtGui.QPixmap.fromImage(big)


class GlassPopups(QtCore.QObject):
    """كل القوائم المنبثقة (قوائم الأزرار والنقر الأيمن والقوائم المنسدلة) زجاجية مثل بحث GameHub:
    ما خلفها من نافذة البرنامج يظهر ضبابياً، بزوايا دائرية وحد خفيف."""
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.bgs = {}
        QtWidgets.QApplication.instance().installEventFilter(self)

    @staticmethod
    def _popup(w):
        try:
            return isinstance(w, QtWidgets.QMenu) or w.metaObject().className() == "QComboBoxPrivateContainer"
        except RuntimeError:
            return False

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t not in (QtCore.QEvent.Type.Polish, QtCore.QEvent.Type.Show, QtCore.QEvent.Type.Paint,
                     QtCore.QEvent.Type.Hide):
            return False
        if not isinstance(obj, QtWidgets.QWidget) or not obj.isWindow() and t != QtCore.QEvent.Type.Polish \
                or not self._popup(obj):
            return False
        try:
            if t == QtCore.QEvent.Type.Polish:
                if not obj.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground):
                    obj.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
                    obj.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
                    obj.setWindowFlag(Qt.WindowType.NoDropShadowWindowHint, True)
            elif t == QtCore.QEvent.Type.Show:
                self.bgs[id(obj)] = self._backdrop(obj)
            elif t == QtCore.QEvent.Type.Hide:
                self.bgs.pop(id(obj), None)
            elif t == QtCore.QEvent.Type.Paint:
                self._paint(obj)
        except RuntimeError:
            pass
        return False

    def _backdrop(self, w):
        """لقطة ضبابية لما تحت القائمة من نافذة البرنامج (وما خارجها يبقى لون اللوحة)."""
        m = self.main
        g = w.geometry()
        tl = m.mapFromGlobal(g.topLeft())
        rect = QtCore.QRect(tl, g.size())
        inter = rect.intersected(m.rect())
        if inter.isEmpty():
            return None
        canvas = QtGui.QPixmap(g.size())
        canvas.fill(QtGui.QColor(colors.get("panel", "#1C1D1F")))
        p = QtGui.QPainter(canvas)
        p.drawPixmap(inter.topLeft() - rect.topLeft(), m.grab(inter))
        p.end()
        return blur_pixmap(canvas, g.width(), g.height(), 12)

    def _paint(self, w):
        p = QtGui.QPainter(w)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        r = QtCore.QRectF(w.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QtGui.QPainterPath()
        path.addRoundedRect(r, 14, 14)
        p.setClipPath(path)
        bg = self.bgs.get(id(w))
        if bg is not None:
            p.drawPixmap(0, 0, bg)
        c = QtGui.QColor(colors.get("panel", "#1C1D1F"))
        c.setAlpha(150 if bg is not None else 245)
        p.fillPath(path, c)
        p.setClipping(False)
        pen = QtGui.QPen(QtGui.QColor(255, 255, 255, 36))
        pen.setWidthF(1.0)
        p.setPen(pen)
        p.drawPath(path)
        p.end()


class RailButton(QtWidgets.QToolButton):
    """زر الشريط الجانبي. ممدداً بالأسماء: الأيقونة في بداية السطر والاسم بعدها، وكل الصفوف بعرض واحد
    (QToolButton يوسّط المحتوى فتتبعثر الأيقونات)."""
    def paintEvent(self, ev):
        if self.toolButtonStyle() != Qt.ToolButtonStyle.ToolButtonTextBesideIcon or not self.text().strip():
            return super().paintEvent(ev)
        try:
            p = QtWidgets.QStylePainter(self)
            opt = QtWidgets.QStyleOptionToolButton()
            self.initStyleOption(opt)
            icon, txt = QtGui.QIcon(self.icon()), self.text().strip()  # نسخة: opt.icon في PySide مرجع يُمسح بعد سطر
            opt.text, opt.icon = "", QtGui.QIcon()
            p.drawComplexControl(QtWidgets.QStyle.ComplexControl.CC_ToolButton, opt)  # الخلفية من الأنماط
            rtl = self.isRightToLeft()
            r = self.rect().adjusted(12, 0, -12, 0)
            box, gap = 20, 12  # الأيقونة في مربع ثابت: تكبر عند التمرير دون أن يتحرك النص
            isz = self.iconSize()
            bx = r.right() - box + 1 if rtl else r.left()
            hot = self.isChecked() or self.underMouse()
            p.setOpacity(1.0 if hot else 0.72)
            p.drawPixmap(bx + (box - isz.width()) // 2, (self.height() - isz.height()) // 2, icon.pixmap(isz))
            p.setOpacity(1.0)
            f = QtGui.QFont(self.font())
            f.setPixelSize(DS_FONT[2])
            p.setFont(f)
            tw = r.width() - box - gap
            tr = QtCore.QRect(r.left(), 0, tw, self.height()) if rtl \
                else QtCore.QRect(r.left() + box + gap, 0, tw, self.height())
            p.setPen(_qc("text" if hot else "muted", "#C9CDD6"))
            # AlignAbsolute: بدونه يعكس Qt «يمين» إلى يسار في واجهة من اليمين لليسار
            al = (Qt.AlignmentFlag.AlignRight if rtl else Qt.AlignmentFlag.AlignLeft) | Qt.AlignmentFlag.AlignVCenter \
                | Qt.AlignmentFlag.AlignAbsolute
            p.drawText(tr, int(al), QtGui.QFontMetrics(f).elidedText(txt, Qt.TextElideMode.ElideRight, tw))
            p.end()
        except RuntimeError:
            pass


class StepDot(QtWidgets.QWidget):
    """علامة مرحلة في «العمليات»: صح أخضر (تمت)، دائرة ذهبية بنقطة (الآن)، دائرة رفيعة (لم تبدأ)."""
    def __init__(self):
        super().__init__()
        self.setFixedSize(28, 28)
        self.state = "wait"

    def set_state(self, st):
        if st != self.state:
            self.state = st
            self.update()

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        r = QtCore.QRectF(self.rect())
        if self.state == "done":
            bg = QtGui.QColor(_qc("ok", "#8CCB9B"))
            bg.setAlpha(46)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bg)
            p.drawEllipse(r)
            p.setPen(QtGui.QPen(_qc("ok", "#8CCB9B"), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                                Qt.PenJoinStyle.RoundJoin))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolyline(QtGui.QPolygonF([QtCore.QPointF(9, 14.5), QtCore.QPointF(12.5, 18), QtCore.QPointF(19, 10.5)]))
        elif self.state == "now":
            c = _qc("accent", "#E0BC72")
            p.setPen(QtGui.QPen(c, 2))
            p.drawEllipse(r.adjusted(1, 1, -1, -1))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            p.drawEllipse(r.center(), 5, 5)
        else:
            p.setPen(QtGui.QPen(_qc("wait", "#3A3E47"), 1))
            p.drawEllipse(r.adjusted(0.5, 0.5, -0.5, -0.5))
        p.end()


class RailJob(QtWidgets.QFrame):
    """صندوق «يُعرّب الآن» أسفل الشريط الجانبي: اسم اللعبة وخط التقدّم والوقت الباقي. ضغطة تفتح العمليات.
    مطوياً: النسبة وخطها فقط."""
    def __init__(self, main):
        super().__init__()
        self.main, self.compact = main, True
        self._tm = QtCore.QTimer(self)  # الوقت الباقي يتناقص حتى بين دفعتين
        self._tm.setInterval(1000)
        self._tm.timeout.connect(self.sync)
        self.setObjectName("railJob")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        v = QtWidgets.QVBoxLayout(self)
        v.setSpacing(8)
        self.cap = label("يُعرّب الآن", "railJobTxt")
        self.nm = ElideLabel("", "railJobName")
        self.line = ProgressLine(2)
        self.info = label("", "railJobTxt")
        for w in (self.cap, self.nm, self.line, self.info):
            v.addWidget(w)
        self.set_compact(True)
        self.hide()

    def set_compact(self, on):
        self.compact = on
        self.cap.setVisible(not on)
        self.nm.setVisible(not on)
        self.layout().setContentsMargins(*((0, 0, 0, 10) if on else (4, 0, 4, 18)))
        self.info.setAlignment(Qt.AlignmentFlag.AlignCenter if on else
                               Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)  # Left = بداية السطر
        self.sync()

    def sync(self):
        m = self.main
        try:
            busy, ri = getattr(m, "busy", False), getattr(m, "refine_info", None)
            if not busy and ri and m.refine_root:  # التحسين في الخلفية: العدّاد نفسه
                _, name, how, d, n = ri
                self._show("تُحسَّن الترجمة", name, d, n, "%d٪" % (d * 100 // n) if n else "", "تحسين " + how)
                return
            root = getattr(m, "job_root", None) or (busy and m.job_log_root)
            if not (busy and root):
                self._tm.stop()
                self.hide()
                return
            self.cap.setText("يُعرّب الآن" if m.job_root else "تُترجم نصوصها")
            d, n = getattr(m, "job_prog", (0, 0))
            name = (lib_get(root) or {}).get("name") or game_name(root)
            if self.nm.text() != name:
                self.nm.setText(name)
            self.line.setRange(0, n or 0)
            self.line.setValue(d if n else 0)
            st = STAGES[min(getattr(m, "job_stage", 0), len(STAGES) - 1)]
            pct = "%d٪" % (d * 100 // n) if n else ""
            if self.compact:
                self.info.setText(pct or "…")
            else:
                left = job_eta_text(time.time() - m.t0, d, n)
                self.info.setText("، ".join(x for x in (pct, left) if x) if n else st + "…")
            self.setToolTip("%s: %s" % (name, st))
            self.show()
            if not self._tm.isActive():
                self._tm.start()
        except RuntimeError:
            pass

    def _show(self, cap, name, d, n, info, tip):
        self.cap.setText(cap)
        self.nm.setText(name)
        self.line.setRange(0, n or 0)
        self.line.setValue(d if n else 0)
        self.info.setText(info)
        self.setToolTip("%s: %s" % (name, tip))
        self.show()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.main.go(5)


class RailTip(QtWidgets.QWidget):
    """فقاعة اسم القسم بجانب أيقونة الشريط عند الوقوف عليها (مثل «Library» في GameHub)، بسهم يشير للأيقونة."""
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.text = ""
        self.hide()
        self.fx = QtWidgets.QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.fx)
        self.an = QtCore.QPropertyAnimation(self.fx, b"opacity", self)
        self.an.setDuration(DS_MOTION["fast"])

    def show_for(self, btn, text, side):
        par = self.parentWidget()
        self.text = text
        f = self.font()
        f.setPixelSize(14)
        f.setWeight(QtGui.QFont.Weight.DemiBold)
        self.setFont(f)
        fm = QtGui.QFontMetrics(f)
        w, h, arrow = fm.horizontalAdvance(text) + 32, 40, 8
        self.resize(w + arrow, h)
        c = btn.mapTo(par, btn.rect().center())
        sg = side.geometry()
        rtl = par.isRightToLeft()
        x = sg.left() - self.width() - 2 if rtl else sg.right() + 3
        self.rtl = rtl
        self.move(x, c.y() - h // 2)
        self.raise_()
        self.show()
        self.an.stop()
        self.an.setStartValue(0.0)
        self.an.setEndValue(1.0)
        self.an.start()
        self.update()

    def paintEvent(self, ev):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        arrow = 8
        h = self.height()
        body = QtCore.QRectF(0 if self.rtl else arrow, 0, self.width() - arrow, h).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QtGui.QPainterPath()
        path.addRoundedRect(body, 12, 12)
        tri = QtGui.QPolygonF()
        if self.rtl:  # السهم على اليمين نحو الشريط
            tri << QtCore.QPointF(body.right() - 1, h / 2 - 7) << QtCore.QPointF(self.width(), h / 2) \
                << QtCore.QPointF(body.right() - 1, h / 2 + 7)
        else:
            tri << QtCore.QPointF(body.left() + 1, h / 2 - 7) << QtCore.QPointF(0, h / 2) \
                << QtCore.QPointF(body.left() + 1, h / 2 + 7)
        path.addPolygon(tri)
        path = path.simplified()
        c = QtGui.QColor(colors.get("panel2", "#242527"))
        c.setAlpha(240)
        p.fillPath(path, c)
        p.setPen(QtGui.QPen(QtGui.QColor(255, 255, 255, 30), 1.0))
        p.drawPath(path)
        p.setPen(QtGui.QColor(colors.get("text", "#E8EAF0")))
        p.drawText(body, int(Qt.AlignmentFlag.AlignCenter), self.text)
        p.end()


def segment(options, cb):
    """اختيار متلاصق (الكل / معرّبة / بانتظار التعريب): options = [(المفتاح، النص)]، وcb(المفتاح) عند الضغط."""
    f = QtWidgets.QFrame()
    f.setObjectName("seg")
    f.setSizePolicy(QtWidgets.QSizePolicy.Policy.Maximum, QtWidgets.QSizePolicy.Policy.Fixed)
    h = QtWidgets.QHBoxLayout(f)
    h.setContentsMargins(3, 3, 3, 3)
    h.setSpacing(0)
    grp = QtWidgets.QButtonGroup(f)
    f.btns, f.last = {}, None

    def pick(k):
        f.last = k
        cb(k)

    def toggled(b, k, on):  # VoiceOver يقلب الزر بلا «clicked»: كان الاختيار يتغير شكلاً ولا يحدث شيء
        def late():
            try:
                if b.isChecked() and f.last != k:
                    pick(k)
            except RuntimeError:  # أُغلقت الصفحة
                pass
        if on:
            QtCore.QTimer.singleShot(0, late)
    for k, t in options:
        b = button(t, "segBtn", lambda k=k: pick(k))
        b.setCheckable(True)
        b.toggled.connect(lambda on, b=b, k=k: toggled(b, k, on))
        grp.addButton(b)
        h.addWidget(b)
        f.btns[k] = b
    return f


class ChoiceCard(QtWidgets.QAbstractButton):
    """اختيار واحد من عدة ببطاقة: دائرة، وعنوان وشارة، وسطر شرح. المختار بحدّ ذهبي."""
    def __init__(self, title, desc, tag=""):
        super().__init__()
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(title)
        self.setAccessibleDescription(desc)
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Minimum)
        h = QtWidgets.QHBoxLayout(self)
        h.setContentsMargins(18, 16, 50, 16)  # الهامش الأيمن مكان الدائرة
        v = QtWidgets.QVBoxLayout()
        v.setSpacing(3)
        t = QtWidgets.QHBoxLayout()
        t.setSpacing(8)
        t.addWidget(ar_label(title, "setTitle"))
        if tag:
            t.addWidget(pill(tag))
        t.addStretch(1)
        v.addLayout(t)
        v.addWidget(ar_label(desc, "setDesc", True))
        h.addLayout(v)
        for x in self.findChildren(QtWidgets.QLabel):
            x.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def sizeHint(self):
        return self.layout().sizeHint()

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self.layout().heightForWidth(w)

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        on = self.isChecked()
        acc = _qc("accent", "#E0BC72")
        edge = acc if on else _qc("muted", "#A6A6A6") if self.hasFocus() or self.underMouse() else _qc("border", "#242424")
        p.setPen(QtGui.QPen(edge, 1))
        p.setBrush(_qc("panel", "#1C1D1F") if on else Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QtCore.QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 14, 14)
        c = QtCore.QPointF(self.width() - 27, 28)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QtGui.QPen(acc, 5) if on else QtGui.QPen(_qc("faint", "#727272"), 1.5))
        p.drawEllipse(c, 6.5 if on else 8.5, 6.5 if on else 8.5)
        p.end()


class SourceTab(QtWidgets.QAbstractButton):
    """تبويب مصدر في المكتبة: الاسم وعدد ألعابه خافتاً، وخط تحته حين يُختار."""
    def __init__(self, text, n):
        super().__init__()
        self.n = "{:,}".format(n) if isinstance(n, int) else str(n)  # "" = تبويب بلا عدد
        self.setText(text)
        self.setObjectName("sourceTab")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAccessibleName("%s، %s" % (text, n) if self.n else text)
        f = QtGui.QFont(self.font())
        f.setPixelSize(18 if BIGMODE["on"] else 14)
        self.setFont(f)
        self._fit()

    def _fit(self):
        fm = QtGui.QFontMetrics(self.font())
        self.tw, self.nw = fm.horizontalAdvance(self.text()), fm.horizontalAdvance(self.n)
        self.setFixedSize(self.tw + (6 + self.nw if self.n else 0), fm.height() + 14)

    def set_count(self, n):
        n = "{:,}".format(n)
        if n != self.n:
            self.n = n
            self.setAccessibleName("%s، %s" % (self.text(), n))
            self._fit()
            self.update()

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        rtl, w, h = self.isRightToLeft(), self.width(), self.height() - 12
        al = int(Qt.AlignmentFlag.AlignCenter)
        on = self.isChecked()
        p.setPen(_qc("text" if on or self.underMouse() else "muted", "#EBEBEB"))
        p.drawText(QtCore.QRect(w - self.tw if rtl else 0, 0, self.tw, h), al, self.text())
        p.setPen(_qc("faint", "#727272"))
        p.drawText(QtCore.QRect(0 if rtl else w - self.nw, 0, self.nw, h), al, self.n)
        if on:
            p.fillRect(0, self.height() - 2, w, 2, _qc("text", "#EBEBEB"))
        elif self.hasFocus():
            p.fillRect(0, self.height() - 2, w, 2, _qc("accent", "#E0BC72"))


def empty_state(icon, title, desc, btn_text=None, cb=None, compact=False):
    """حالة فارغة بأسلوب GameHub: أيقونة في دائرة، عنوان، جملة شرح، وزر يقود للخطوة التالية."""
    w = QtWidgets.QFrame()
    w.setObjectName("emptyState")
    v = QtWidgets.QVBoxLayout(w)
    v.setContentsMargins(20, 18 if compact else 40, 20, 18 if compact else 40)
    v.setSpacing(10)
    v.setAlignment(Qt.AlignmentFlag.AlignCenter)
    ic = QtWidgets.QLabel()
    ic.setObjectName("emptyIcon")
    s = 44 if compact else 64
    ic.setFixedSize(s, s)
    ic.setProperty("small", "true" if compact else "false")  # زاوية أكبر من نصف العرض يتجاهلها Qt فتصير مربعة
    ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
    ic.setPixmap(make_icon(icon, colors.get("muted", "#A6A6A6"), s // 2).pixmap(s // 2, s // 2))
    v.addWidget(ic, 0, Qt.AlignmentFlag.AlignHCenter)
    t = label(title, "emptyTitle")
    t.setAlignment(Qt.AlignmentFlag.AlignCenter)
    v.addWidget(t)
    if desc:
        d = label(desc, "muted", True)
        d.setAlignment(Qt.AlignmentFlag.AlignCenter)
        d.setMaximumWidth(460)
        v.addWidget(d, 0, Qt.AlignmentFlag.AlignHCenter)
    if btn_text and cb:
        b = button(btn_text, "pillBtn", cb)
        v.addSpacing(4)
        v.addWidget(b, 0, Qt.AlignmentFlag.AlignHCenter)
        w.btn = b
    return w


class GlassFilters(QtWidgets.QFrame):
    """لوحة فلاتر زجاجية (مثل Filter في GameHub): ما خلفها يظهر ضبابياً، وكل مجموعة شرائح تختار عنصراً من
    قائمة منسدلة مخفية (فتبقى منطق الفلترة كما هو)، وزر «إعادة ضبط». تُغلق بالنقر خارجها أو Esc."""
    GLASS = True  # ما خلفها يظهر ضبابياً. لوحة يتغير ما خلفها وهي مفتوحة: لون صلب

    def __init__(self, host, anchor, groups, on_change=None):
        super().__init__(host)
        self.setObjectName("glassPanel")
        self.host, self.anchor, self.groups, self.on_change = host, anchor, groups, on_change
        self.chips = []
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(20, 16, 20, 18)
        v.setSpacing(10)
        top = QtWidgets.QHBoxLayout()
        top.addWidget(label("فلترة", "glassTitle"))
        top.addStretch(1)
        top.addWidget(button("إعادة ضبط", "link", self.reset))
        v.addLayout(top)
        for title, cb in groups:
            v.addWidget(label(title, "glassH"))
            row = QtWidgets.QWidget()
            fl = FlowLayout(row, 8)
            for i in range(cb.count()):
                c = QtWidgets.QPushButton(cb.itemText(i))
                c.setObjectName("fChip")
                c.setCheckable(True)
                c.setCursor(Qt.CursorShape.PointingHandCursor)
                if not cb.itemIcon(i).isNull():
                    c.setIcon(cb.itemIcon(i))
                    c.setIconSize(QtCore.QSize(14, 14))
                c.clicked.connect(lambda _=False, cb=cb, i=i: self.pick(cb, i))
                fl.addWidget(c)
                self.chips.append((cb, i, c))
            v.addWidget(row)
        v.addStretch(1)  # لا فراغات كبيرة بين العنوان والشرائح
        self.sync()
        w_ = min(460, max(320, host.width() // 3))
        self.setFixedWidth(w_)
        self.layout().activate()
        h_ = self.layout().totalHeightForWidth(w_) if self.layout().hasHeightForWidth() else -1
        self.setFixedHeight(h_ if h_ > 0 else self.layout().totalSizeHint().height())  # الشرائح داخل اللوحة
        self.bg = None
        self.place()
        QtWidgets.QApplication.instance().installEventFilter(self)
        self.show()
        self.raise_()
        self.setFocus()

    def place(self):
        a = self.anchor.mapTo(self.host, QtCore.QPoint(0, self.anchor.height() + 8))
        x = a.x() + self.anchor.width() - self.width() if self.isRightToLeft() else a.x()
        x = max(8, min(x, self.host.width() - self.width() - 8))
        y = min(a.y(), max(8, self.host.height() - self.height() - 8))
        rect = QtCore.QRect(x, y, self.width(), self.height())
        try:  # لقطة لما خلف اللوحة، مصغّرة ثم مكبّرة = ضباب
            self.bg = blur_pixmap(self.host.grab(rect), rect.width(), rect.height()) if self.GLASS else None
        except Exception:  # noqa
            self.bg = None
        self.setGeometry(rect)

    def sync(self):
        for cb, i, c in self.chips:
            c.setChecked(cb.currentIndex() == i)

    def pick(self, cb, i):
        cb.setCurrentIndex(i)
        self.sync()
        self.on_change and self.on_change()

    def reset(self):
        for _t, cb in self.groups:
            cb.setCurrentIndex(0)
        self.sync()
        self.on_change and self.on_change()

    def close_panel(self):
        try:
            QtWidgets.QApplication.instance().removeEventFilter(self)
            self.hide()
            self.deleteLater()
        except RuntimeError:
            pass

    def eventFilter(self, obj, ev):
        t = ev.type()
        try:
            if t == QtCore.QEvent.Type.MouseButtonPress and isinstance(obj, QtWidgets.QWidget) \
                    and obj.window() is self.window() and not (obj is self or self.isAncestorOf(obj)) \
                    and obj is not self.anchor:
                self.close_panel()
            elif t == QtCore.QEvent.Type.KeyPress and ev.key() == Qt.Key.Key_Escape and self.isVisible():
                self.close_panel()
                return True
        except RuntimeError:
            pass
        return False

    def paintEvent(self, ev):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        r = QtCore.QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QtGui.QPainterPath()
        path.addRoundedRect(r, 18, 18)
        p.setClipPath(path)
        if self.bg is not None:
            p.drawPixmap(0, 0, self.bg)
        c = QtGui.QColor(colors.get("panel", "#1C1D1F"))
        c.setAlpha(165 if self.GLASS else 255)
        p.fillPath(path, c)
        p.setClipping(False)
        pen = QtGui.QPen(QtGui.QColor(255, 255, 255, 34))
        pen.setWidthF(1.0)
        p.setPen(pen)
        p.drawPath(path)
        p.end()


class FacetPanel(GlassFilters):
    """لوحة فلترة المتجر: كل الأنواع، وكل الوسوم مع بحث فيها. sel: {المجموعة: [القيم]} تُعدَّل في مكانها."""
    FEW = 36  # المعروض من الوسوم قبل «عرض كل الوسوم»

    def __init__(self, host, anchor, facets, sel, on_change):
        QtWidgets.QFrame.__init__(self, host)
        self.setObjectName("glassPanel")
        self.host, self.anchor, self.facets, self.sel, self.on_change = host, anchor, facets, sel, on_change
        self.chips, self.all_tags = [], False
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(20, 16, 8, 14)
        v.setSpacing(8)
        top = QtWidgets.QHBoxLayout()
        top.setContentsMargins(0, 0, 12, 0)
        top.addWidget(label("الأنواع والوسوم", "glassTitle"))
        top.addStretch(1)
        top.addWidget(button("إعادة ضبط", "link", self.reset))
        v.addLayout(top)
        self.area = QtWidgets.QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QtWidgets.QWidget()
        body.setObjectName("scrollBody")
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(0, 0, 12, 0)
        bv.setSpacing(8)
        self.find = self.tag_row = None
        for g in facets:
            head = label(g["title"] + ("  %d" % len(g["items"]) if g["id"] == "tags" else ""), "glassH")
            bv.addWidget(head)
            row = QtWidgets.QWidget()
            FlowLayout(row, 8)
            if g["id"] == "tags":
                self.find = QtWidgets.QLineEdit()
                self.find.setObjectName("searchBox")
                self.find.setPlaceholderText("ابحث في الوسوم بالعربية أو الإنجليزية")
                self.find.setClearButtonEnabled(True)
                self.find.textChanged.connect(lambda *_: self.fill_tags())
                bv.addWidget(self.find)
                self.tag_row, self.tag_grp = row, g
            else:
                self.add_chips(row, g, g["items"])
            bv.addWidget(row)
        self.more = button("", "link", self.toggle_all)
        bv.addWidget(self.more, 0, Qt.AlignmentFlag.AlignLeft)
        bv.addStretch(1)
        self.area.setWidget(body)
        v.addWidget(self.area, 1)
        self.fill_tags()
        self.setFixedWidth(min(560, max(360, host.width() * 2 // 5)))
        below = host.height() - anchor.mapTo(host, QtCore.QPoint(0, anchor.height())).y() - 16
        self.setFixedHeight(max(360, min(720, below)))  # تحت الزر فلا تغطيه
        self.bg = None
        self.place()
        QtWidgets.QApplication.instance().installEventFilter(self)
        self.show()
        self.raise_()
        self.setFocus()

    def add_chips(self, row, g, items):
        for val, text, orig in items:
            c = QtWidgets.QPushButton(text)
            c.setObjectName("fChip")
            c.setCheckable(True)
            c.setChecked(val in (self.sel.get(g["id"]) or []))
            c.setCursor(Qt.CursorShape.PointingHandCursor)
            if orig != text:
                c.setToolTip(orig)
            c.clicked.connect(lambda _=False, g=g, val=val: self.pick(g, val))
            row.layout().addWidget(c)
            self.chips.append((g, val, c))

    def fill_tags(self):
        if self.tag_row is None:
            self.more.hide()
            return
        g, lay = self.tag_grp, self.tag_row.layout()
        while lay.count():
            w = lay.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        self.chips = [x for x in self.chips if x[0] is not g]
        q = self.find.text().strip().lower()
        on = self.sel.get("tags") or []
        items = [x for x in g["items"] if q in x[1].lower() or q in x[2].lower()] if q else g["items"]
        free = g.get("free")  # متجر يقبل أي وسم: ما ليس في القائمة يُجرَّب كما كتبته
        val = free(q) if free and q else ""
        if val and not any(x[0] == val for x in g["items"]):
            items = items + [(val, "جرّب الوسم «%s»" % q, q)]
        cut = items if q or self.all_tags else items[:self.FEW]
        cut = [x for x in g["items"] if x[0] in on] + [x for x in cut if x[0] not in on]  # المختارة أولاً دائماً
        self.add_chips(self.tag_row, g, cut)
        self.more.setVisible(not q and len(items) > self.FEW)
        self.more.setText("عرض أقل" if self.all_tags else "عرض كل الوسوم (%d)" % len(items))
        self.tag_row.updateGeometry()

    def toggle_all(self):
        self.all_tags = not self.all_tags
        self.fill_tags()

    def sync(self):
        for g, val, c in self.chips:
            c.setChecked(val in (self.sel.get(g["id"]) or []))

    def pick(self, g, val):
        now = self.sel.get(g["id"]) or []
        if val not in now and not any(x[0] == val for x in g["items"]):  # وسم كتبته بنفسك: يبقى في القائمة
            q = self.find.text().strip()
            g["items"].append((val, q, q))
        self.sel[g["id"]] = [x for x in now if x != val] if val in now else (now if g["multi"] else []) + [val]
        self.sync()
        self.on_change()

    def reset(self):
        self.sel.clear()
        self.sync()
        self.on_change()


class RailExpander(QtCore.QObject):
    """الشريط الجانبي فوق الصفحات: أيقونات فقط، ويتمدد بأسماء الأقسام عند الوقوف عليه (مثل GameHub)
    بدون أن تتحرك الصفحة تحته. ph: مكانه الثابت في التخطيط، side: الشريط نفسه (ابن النافذة)."""
    def __init__(self, ph, side, rail, layout, buttons, collapsed=70, expanded=DS_RAIL_W):
        super().__init__(side)
        self.ph, self.side, self.rail, self.lay, self.buttons = ph, side, rail, layout, buttons
        self.collapsed, self.expanded, self.w, self.on = collapsed, expanded, collapsed, False
        self.anim = None
        self.rail_btn_ref = None  # زر الطي (في رأس الشريط): يصغر مع الأزرار حين يضيق الطول
        self.pinned = False  # ممدد بزر «توسيع الشريط»: يزيح الصفحة بدل أن يطفو فوقها
        self.hover = bool(cfg.get("rail_hover", False))  # التمدد بالوقوف عليه اختياري (من الإعدادات)
        self.on_pin = None
        self.on_labels = None  # (ممدد؟) ← رأس الشريط: اسم البرنامج وزر الطي بجانب الشعار أو تحته
        self.timer = QtCore.QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(280)  # مرور سريع فوق الشريط لا يفتحه
        self.timer.timeout.connect(lambda: self.set_expanded(True))
        ph.installEventFilter(self)
        rail.installEventFilter(self)
        self.tip = RailTip(side.parentWidget())  # اسم القسم في فقاعة عند الوقوف على أيقونته
        for b, _t in buttons:
            try:
                b.setProperty("tipText", b.toolTip())
                b.setToolTip("")  # الفقاعة بدل التلميح العادي (تبقى للقارئ الصوتي)
                if not b.accessibleName():
                    b.setAccessibleName(_t)
                b.installEventFilter(self)
            except RuntimeError:
                pass

    def sync(self):
        try:
            if not self.ph.isVisible():
                self.side.hide()
                return
            g = self.ph.geometry()
            x = g.right() + 1 - self.w if self.ph.isRightToLeft() else g.x()
            self.side.setGeometry(x, g.y(), self.w, g.height())
            self.side.show()
            self.side.raise_()
        except RuntimeError:
            pass

    def fit(self):
        """يكيّف الشريط مع مساحته الفعلية: النافذة الصغيرة (960×640) تعطيه أقل من عرضه وطوله المفترضين،
        فكانت الصفوف تتجاوز حافته (الأيقونات مقصوصة) وزر الطي يختبئ تحت الشعار."""
        try:
            m = self.lay.contentsMargins()
            avail_w = self.rail.width() - 1 - m.left() - m.right()
            rows = [b for b, _t in self.buttons if isinstance(b, RailButton) and b.isVisible()]
            if self.on and avail_w > 60:
                w = min(self.row_width(), avail_w)
                for b in rows:
                    if b.width() != w:
                        b.setFixedWidth(w)
            # الطول: الأزرار تصغر (حتى 32) إلى أن يتسع كل شيء
            if not self.on and self.rail_btn_ref is not None:
                rows.append(self.rail_btn_ref)
            for b in rows:
                b.setFixedHeight(DS_NAV_H if self.on and isinstance(b, RailButton) else 40)
            need, have = self.lay.minimumSize().height(), self.rail.height()
            if have > 100 and need > have and rows:
                h = max(32, 40 - -(-(need - have) // len(rows)))
                for b in rows:
                    b.setFixedHeight(h)
        except RuntimeError:
            pass

    def eventFilter(self, obj, ev):
        t = ev.type()
        if obj is self.rail and t == QtCore.QEvent.Type.Resize:
            QtCore.QTimer.singleShot(0, self.fit)
        if obj is self.ph and t in (QtCore.QEvent.Type.Resize, QtCore.QEvent.Type.Move, QtCore.QEvent.Type.Show,
                                    QtCore.QEvent.Type.Hide):
            if t == QtCore.QEvent.Type.Hide:
                self.tip.hide()
            if t == QtCore.QEvent.Type.Hide and self.on:
                self.set_expanded(False, animate=False)
            if t in (QtCore.QEvent.Type.Resize, QtCore.QEvent.Type.Move):
                self.sync()  # في اللحظة نفسها: الشريط طافٍ فوق مكانه، وتأجيله إطاراً يفصله عن النافذة أثناء تغيير حجمها
            QtCore.QTimer.singleShot(0, self.sync)
        elif t in (QtCore.QEvent.Type.Enter, QtCore.QEvent.Type.Leave, QtCore.QEvent.Type.MouseButtonPress) \
                and obj is not self.rail and obj is not self.ph:
            if t == QtCore.QEvent.Type.Enter and not self.on:
                txt = next((tt for bb, tt in self.buttons if bb is obj), "")
                if txt:
                    self.tip.show_for(obj, txt, self.side)
            else:
                self.tip.hide()
        elif obj is self.rail and not self.pinned:
            if t == QtCore.QEvent.Type.Enter and self.hover:
                self.timer.start()
            elif t == QtCore.QEvent.Type.Leave:
                self.timer.stop()
                if self.on:
                    self.set_expanded(False)
        return False

    def row_width(self):
        """عرض صفوف الشريط الممدد: كلها بعرض واحد، وبينها وبين حافة الشريط مسافة (لا تلتصق الخلفية بالحافة)."""
        m = self.lay.contentsMargins()
        return self.expanded - 1 - m.left() - m.right()

    def _labels(self, on):
        if on:
            self.lay.setContentsMargins(DS_SPACE[2], DS_SPACE[3], DS_SPACE[2], DS_SPACE[3])
        for b, txt in self.buttons:
            try:
                if b.property("noLabel"):
                    continue
                if on:
                    b.setText(txt)
                    b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                    b.setFixedSize(self.row_width(), DS_NAV_H)
                else:
                    b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
                    b.setText("")
                    b.setFixedSize(40, 40)
                self.lay.setAlignment(b, Qt.AlignmentFlag.AlignHCenter)
            except RuntimeError:
                pass
        if not on:
            self.lay.setContentsMargins(5, 20, 5, 12)
        if self.on_labels:
            self.on_labels(on)
        QtCore.QTimer.singleShot(0, self.fit)

    def set_pinned(self, on):
        """زر «توسيع الشريط»: ممدد دائماً ويأخذ مكانه في الصفحة، أو أيقونات فقط."""
        self.pinned = bool(on)
        self.timer.stop()
        try:
            self.ph.setFixedWidth(self.expanded if on else self.collapsed)
        except RuntimeError:
            return
        # بلا حركة: مكان الشريط في الصفحة يتغير فوراً، فلو تحرك الشريط نفسه تدريجياً انفصل عن الصفحة لحظة
        self.set_expanded(on, animate=False)
        if on:
            self.side.setGraphicsEffect(None)  # مثبت: لا ظل (ليس فوق الصفحة)
        self.on_pin and self.on_pin(self.pinned)

    def set_expanded(self, on, animate=True):
        if on:
            self.tip.hide()
        if on == self.on and (self.anim is None or self.anim.state() != QtCore.QAbstractAnimation.State.Running):
            return
        self.on = on
        if on:
            self._labels(True)
        if on and not self.pinned:
            fx = QtWidgets.QGraphicsDropShadowEffect(self.side)
            fx.setBlurRadius(36)
            fx.setOffset(0, 6)
            fx.setColor(QtGui.QColor(0, 0, 0, 140))
            self.side.setGraphicsEffect(fx)
        if self.anim is not None:
            self.anim.stop()
        target = self.expanded if on else self.collapsed
        if not animate:
            self.w = target
            self._done(on)
            return
        an = QtCore.QVariantAnimation(self)
        an.setStartValue(float(self.w))
        an.setEndValue(float(target))
        an.setDuration(DS_MOTION["base" if on else "fast"])
        an.setEasingCurve(QtCore.QEasingCurve.Type.OutQuart)
        an.valueChanged.connect(lambda v: (setattr(self, "w", int(v)), self.sync()))
        an.finished.connect(lambda on=on: self._done(on))
        self.anim = an
        an.start()

    def _done(self, on):
        if not on and not self.on:
            self._labels(False)
            self.side.setGraphicsEffect(None)
        self.sync()


class ArabizeButton(QtWidgets.QPushButton):
    """زر التعريب الواحد في كبسولة صفحة اللعبة: «عرّب الآن» ← «جارٍ التعريب 45%» (يمتلئ بالتقدم)
    ← «أكمل التعريب» / «تحديث التعريب». يختفي حين تكون اللعبة معرّبة وسليمة (زر التشغيل يصير «العب معرّبة»)."""
    def __init__(self, cb):
        super().__init__("عرّب الآن")
        self.setObjectName("arabizeBtn")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked.connect(lambda *_: cb())
        self.state, self.pct = "plain", None  # pct: None بلا تقدم، ‎-1‎ غير معروف بعد، 0..1
        self._t = QtCore.QTimer(self)
        self._t.setInterval(40)
        self._t.timeout.connect(self.update)

    def set_state(self, state, text, pct=None, tip=""):
        changed = (state, text) != (self.state, self.text())
        self.state, self.pct = state, pct
        self.setText(text)
        self.setToolTip(tip)
        self.setProperty("astate", state)
        if changed:
            self.style().unpolish(self)
            self.style().polish(self)
        if pct is not None and pct < 0:
            self._t.start()
        else:
            self._t.stop()
        self.update()
        return changed

    def paintEvent(self, ev):
        super().paintEvent(ev)
        if self.pct is None:
            return
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        r = QtCore.QRectF(self.rect()).adjusted(1, 1, -1, -1)
        path = QtGui.QPainterPath()
        path.addRoundedRect(r, 11, 11)
        p.setClipPath(path)
        rtl = self.isRightToLeft()
        fill = _qc("accent", "#E0BC72")
        fill.setAlpha(80)
        if self.pct >= 0:  # الجزء المنجز يمتلئ من بداية السطر (اليمين بالعربية)
            w = r.width() * max(0.0, min(1.0, self.pct))
            p.fillRect(QtCore.QRectF(r.right() - w if rtl else r.left(), r.top(), w, r.height()),
                       fill)
        else:  # العدد لم يُعرف بعد: وميض يمر على الزر
            t = (time.time() * 0.8) % 1.0
            w = r.width() * 0.35
            x = (r.right() - (r.width() + w) * t) if rtl else (r.left() - w + (r.width() + w) * t)
            g = QtGui.QLinearGradient(x, 0, x + w, 0)
            g.setColorAt(0, QtGui.QColor(255, 255, 255, 0))
            g.setColorAt(0.5, QtGui.QColor(255, 255, 255, 80))
            g.setColorAt(1, QtGui.QColor(255, 255, 255, 0))
            p.fillRect(r, g)
        p.end()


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
                self._go(obj, b, 260, QtCore.QEasingCurve.Type.OutQuart)
            elif t == QtCore.QEvent.Type.MouseButtonPress:
                self._go(obj, max(8, int(round(b * 0.82))), 90, QtCore.QEasingCurve.Type.OutQuad)
            else:
                self._go(obj, up if obj.underMouse() else b, 300, QtCore.QEasingCurve.Type.OutBack)
        except RuntimeError:
            pass
        return False

class Notice(TextLabel):
    """رسالة قصيرة عائمة أسفل النافذة بدل شريط الحالة الدائم: تظهر عند الحاجة وتختفي وحدها.
    بنفس دوال QStatusBar (showMessage / clearMessage / currentMessage)."""
    def __init__(self, host):
        super().__init__("", host)
        self.setObjectName("notice")
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.tm = QtCore.QTimer(self)
        self.tm.setSingleShot(True)
        self.tm.timeout.connect(self.clearMessage)
        host.installEventFilter(self)
        self.msg = ""
        self.fx = QtWidgets.QGraphicsOpacityEffect(self)
        self.fx.setOpacity(0.0)
        self.setGraphicsEffect(self.fx)
        self.t = 0.0
        self.an = QtCore.QVariantAnimation(self)  # تصعد وتظهر، وتنزل وتختفي
        self.an.setDuration(DS_MOTION["base"])
        self.an.setEasingCurve(QtCore.QEasingCurve.Type.OutQuart)
        self.an.valueChanged.connect(self._step)
        self.an.finished.connect(lambda: self.msg or self.hide())
        self.hide()

    def _step(self, v):
        self.t = float(v)
        self.fx.setOpacity(self.t)
        self._place()

    def _run(self, to):
        self.an.stop()
        self.an.setStartValue(self.t)
        self.an.setEndValue(to)
        self.an.start()

    def showMessage(self, text, ms=0):
        # الرمز في أول الرسالة (✔ ⟳ 📋 …) كان بديلاً عن أيقونة في الشريط القديم
        text = re.sub(r"^[^\w«(\"'\d%]+", "", text or "").strip()
        if not text:
            self.clearMessage()
            return
        self.msg = text
        self.setText(text)
        self._place()
        self.show()
        self.raise_()
        self._run(1.0)
        self.tm.start(ms or 8000)

    def clearMessage(self):
        self.tm.stop()
        self.msg = ""
        if self.isVisible():
            self._run(0.0)
        else:
            self.hide()

    def currentMessage(self):
        return self.msg

    def _place(self):
        host = self.parentWidget()
        room = max(240, min(720, host.width() - 80))
        self.setWordWrap(False)
        w = self.sizeHint().width()
        if w > room:
            self.setWordWrap(True)
            w = room
        h = self.heightForWidth(w) if self.wordWrap() else self.sizeHint().height()
        self.setGeometry((host.width() - w) // 2, host.height() - h - (76 if BIGMODE["on"] else 24) + round(14 * (1 - self.t)), w, h)  # فوق تلميحات أزرار يد التحكم

    def eventFilter(self, obj, ev):
        if ev.type() == QtCore.QEvent.Type.Resize and self.isVisible():
            self._place()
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
        col = {"ok": colors.get("accent", "#E0BC72"), "warn": colors.get("warn", "#F2C94C"),
               "bad": colors.get("bad", "#F0A8A8")}.get(tone, colors.get("info", "#C9D6EA"))
        ic.setPixmap(make_icon("check" if tone == "ok" else "bolt", col, 22).pixmap(22, 22))
        h.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
        v = QtWidgets.QVBoxLayout()
        v.setSpacing(3)
        t = ar_label(title, "toastTitle", True)
        v.addWidget(t)
        if body:
            b = ar_label(body, "toastBody", True)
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
        x.setIcon(make_icon("close", colors.get("muted", "#A6A6A6"), 14))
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

    def adjustSize(self):
        """الارتفاع من النص الملتف بخطه الفعلي: الحجم المقترح يحسب الأسطر بخط لم تُطبَّق أنماطه فيُقص النص."""
        for w in self.findChildren(QtWidgets.QWidget):
            w.ensurePolished()
        self.layout().invalidate()
        self.setFixedHeight(self.layout().totalHeightForWidth(self.width()))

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
            c = QtGui.QColor(colors.get("accent", "#E0BC72"))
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
        a1.setDuration(DS_MOTION["dialog"])
        a1.setStartValue(QtCore.QPoint(pos.x(), pos.y() + 24))
        a1.setEndValue(pos)
        a1.setEasingCurve(QtCore.QEasingCurve.Type.OutBack)
        a2 = QtCore.QPropertyAnimation(self.fx, b"opacity", self)
        a2.setDuration(DS_MOTION["base"])
        a2.setStartValue(0.0)
        a2.setEndValue(1.0)
        g.addAnimation(a1)
        g.addAnimation(a2)
        g.start(QtCore.QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)
        if self.ms > 0:
            self.tm.start()

    def glide(self, pos):
        a = QtCore.QPropertyAnimation(self, b"pos", self)
        a.setDuration(DS_MOTION["base"])
        a.setEndValue(pos)
        a.setEasingCurve(QtCore.QEasingCurve.Type.OutQuart)
        a.start(QtCore.QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

    def dismiss(self):
        if self.closing:
            return
        self.closing = True
        self.tm.stop()
        g = QtCore.QParallelAnimationGroup(self)
        a1 = QtCore.QPropertyAnimation(self.fx, b"opacity", self)
        a1.setDuration(DS_MOTION["base"])
        a1.setEndValue(0.0)
        a2 = QtCore.QPropertyAnimation(self, b"pos", self)
        a2.setDuration(DS_MOTION["base"])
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

