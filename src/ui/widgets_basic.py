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
    "chev_l": '<path d="M15 5l-7 7 7 7"/>',  # سهما المعرض: رسم لا حرف (‹ › تقلبهما الواجهة العربية)
    "chev_r": '<path d="M9 5l7 7-7 7"/>',
    "power": '<path d="M12 3v9"/><path d="M6.4 6.6a8 8 0 1 0 11.2 0"/>',
    "library": '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/>'
               '<rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
    "translate": '<path d="M4 5h9M8.5 3v2M6 5c0 4 3 7 6 8M11 5c0 4-3 7-6 8"/><path d="M13 21l4-9 4 9M14.5 18h5"/>',
    "book": '<path d="M4 4h6a3 3 0 0 1 3 3v13a2 2 0 0 0-2-2H4z"/><path d="M20 4h-6a3 3 0 0 0-3 3v13a2 2 0 0 1 2-2h7z"/>',
    "settings": '<path d="M10.3 4.3c.4-1.8 2.9-1.8 3.4 0a1.7 1.7 0 0 0 2.6 1.1c1.5-.9 3.3.8 2.4 2.4a1.7 1.7 0 0 0 1 2.5c1.8.4 1.8 2.9 0 3.4a1.7 1.7 0 0 0-1 2.6c.9 1.5-.8 3.3-2.4 2.4a1.7 1.7 0 0 0-2.6 1c-.4 1.8-2.9 1.8-3.4 0a1.7 1.7 0 0 0-2.6-1c-1.5.9-3.3-.8-2.4-2.4a1.7 1.7 0 0 0-1-2.6c-1.8-.4-1.8-2.9 0-3.4a1.7 1.7 0 0 0 1-2.5c-.9-1.6.8-3.3 2.4-2.4c1 .6 2.3.1 2.6-1.1z"/><circle cx="12" cy="12" r="3"/>',  # ترس (Tabler، MIT)
    "theme": '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
    "ops": '<path d="M12 3v11M7.5 9.5L12 14l4.5-4.5"/><path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"/>',
    "back": '<path d="M9 5l7 7-7 7"/>',
    "play": '<path d="M8 5.5v13l10.5-6.5z" fill="#1A1A1C" stroke="#1A1A1C"/>',
    "stop": '<rect x="7" y="7" width="10" height="10" rx="2" fill="#1A1A1C" stroke="#1A1A1C"/>',
    "trash": '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
    "dots": '<circle cx="12" cy="5" r="1.4"/><circle cx="12" cy="12" r="1.4"/><circle cx="12" cy="19" r="1.4"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "panel_open": '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M15 4v16M9 10l-2 2 2 2"/>',
    "panel_close": '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M15 4v16M7 10l2 2-2 2"/>',
    "filter": '<path d="M4 6h16M7 12h10M10 18h4"/>',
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
    "palette": '<path d="M12 21a9 9 0 1 1 9-9c0 1.7-1.3 3-3 3h-1.8a1.7 1.7 0 0 0-1.2 2.9 1.7 1.7 0 0 1-1.2 2.9z"/>'
               '<circle cx="7.5" cy="10.5" r="1"/><circle cx="12" cy="7.5" r="1"/><circle cx="16.5" cy="10.5" r="1"/>',
    "sparkle": '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 17v4M17 19h4"/>',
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
    "package": '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5M16 5.3l-8 4.5"/>',
    "arrow_up": '<path d="M12 19V5M6 11l6-6 6 6"/>',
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
              "＋": "plus", "➕": "plus", "🌍": "share"}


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
        return False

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

# شعارات المنصات الرسمية (مسارات Simple Icons، رخصة CC0) — تُرسم بلون واحد مثل GameHub
BRAND_SVG = {
    "windows": "M3 3h8.5v8.5H3zM12.5 3H21v8.5h-8.5zM3 12.5h8.5V21H3zM12.5 12.5H21V21h-8.5z",
    "mac": "M12.152 6.896c-.948 0-2.415-1.078-3.96-1.04-2.04.027-3.91 1.183-4.961 3.014-2.117 3.675-.546 9.103 1.519 12.09 1.013 1.454 2.208 3.09 3.792 3.039 1.52-.065 2.09-.987 3.935-.987 1.831 0 2.35.987 3.96.948 1.637-.026 2.676-1.48 3.676-2.948 1.156-1.688 1.636-3.325 1.662-3.415-.039-.013-3.182-1.221-3.22-4.857-.026-3.04 2.48-4.494 2.597-4.559-1.429-2.09-3.623-2.324-4.39-2.376-2-.156-3.675 1.09-4.61 1.09zM15.53 3.83c.843-1.012 1.4-2.427 1.245-3.83-1.207.052-2.662.805-3.532 1.818-.78.896-1.454 2.338-1.273 3.714 1.338.104 2.715-.688 3.559-1.701",
    "linux": "M12.504 0c-.155 0-.315.008-.48.021-4.226.333-3.105 4.807-3.17 6.298-.076 1.092-.3 1.953-1.05 3.02-.885 1.051-2.127 2.75-2.716 4.521-.278.832-.41 1.684-.287 2.489a.424.424 0 00-.11.135c-.26.268-.45.6-.663.839-.199.199-.485.267-.797.4-.313.136-.658.269-.864.68-.09.189-.136.394-.132.602 0 .199.027.4.055.536.058.399.116.728.04.97-.249.68-.28 1.145-.106 1.484.174.334.535.47.94.601.81.2 1.91.135 2.774.6.926.466 1.866.67 2.616.47.526-.116.97-.464 1.208-.946.587-.003 1.23-.269 2.26-.334.699-.058 1.574.267 2.577.2.025.134.063.198.114.333l.003.003c.391.778 1.113 1.132 1.884 1.071.771-.06 1.592-.536 2.257-1.306.631-.765 1.683-1.084 2.378-1.503.348-.199.629-.469.649-.853.023-.4-.2-.811-.714-1.376v-.097l-.003-.003c-.17-.2-.25-.535-.338-.926-.085-.401-.182-.786-.492-1.046h-.003c-.059-.054-.123-.067-.188-.135a.357.357 0 00-.19-.064c.431-1.278.264-2.55-.173-3.694-.533-1.41-1.465-2.638-2.175-3.483-.796-1.005-1.576-1.957-1.56-3.368.026-2.152.236-6.133-3.544-6.139zm.529 3.405h.013c.213 0 .396.062.584.198.19.135.33.332.438.533.105.259.158.459.166.724 0-.02.006-.04.006-.06v.105a.086.086 0 01-.004-.021l-.004-.024a1.807 1.807 0 01-.15.706.953.953 0 01-.213.335.71.71 0 00-.088-.042c-.104-.045-.198-.064-.284-.133a1.312 1.312 0 00-.22-.066c.05-.06.146-.133.183-.198.053-.128.082-.264.088-.402v-.02a1.21 1.21 0 00-.061-.4c-.045-.134-.101-.2-.183-.333-.084-.066-.167-.132-.267-.132h-.016c-.093 0-.176.03-.262.132a.8.8 0 00-.205.334 1.18 1.18 0 00-.09.4v.019c.002.089.008.179.02.267-.193-.067-.438-.135-.607-.202a1.635 1.635 0 01-.018-.2v-.02a1.772 1.772 0 01.15-.768c.082-.22.232-.406.43-.533a.985.985 0 01.594-.2zm-2.962.059h.036c.142 0 .27.048.399.135.146.129.264.288.344.465.09.199.14.4.153.667v.004c.007.134.006.2-.002.266v.08c-.03.007-.056.018-.083.024-.152.055-.274.135-.393.2.012-.09.013-.18.003-.267v-.015c-.012-.133-.04-.2-.082-.333a.613.613 0 00-.166-.267.248.248 0 00-.183-.064h-.021c-.071.006-.13.04-.186.132a.552.552 0 00-.12.27.944.944 0 00-.023.33v.015c.012.135.037.2.08.334.046.134.098.2.166.268.01.009.02.018.034.024-.07.057-.117.07-.176.136a.304.304 0 01-.131.068 2.62 2.62 0 01-.275-.402 1.772 1.772 0 01-.155-.667 1.759 1.759 0 01.08-.668 1.43 1.43 0 01.283-.535c.128-.133.26-.2.418-.2zm1.37 1.706c.332 0 .733.065 1.216.399.293.2.523.269 1.052.468h.003c.255.136.405.266.478.399v-.131a.571.571 0 01.016.47c-.123.31-.516.643-1.063.842v.002c-.268.135-.501.333-.775.465-.276.135-.588.292-1.012.267a1.139 1.139 0 01-.448-.067 3.566 3.566 0 01-.322-.198c-.195-.135-.363-.332-.612-.465v-.005h-.005c-.4-.246-.616-.512-.686-.71-.07-.268-.005-.47.193-.6.224-.135.38-.271.483-.336.104-.074.143-.102.176-.131h.002v-.003c.169-.202.436-.47.839-.601.139-.036.294-.065.466-.065zm2.8 2.142c.358 1.417 1.196 3.475 1.735 4.473.286.534.855 1.659 1.102 3.024.156-.005.33.018.513.064.646-1.671-.546-3.467-1.089-3.966-.22-.2-.232-.335-.123-.335.59.534 1.365 1.572 1.646 2.757.13.535.16 1.104.021 1.67.067.028.135.06.205.067 1.032.534 1.413.938 1.23 1.537v-.043c-.06-.003-.12 0-.18 0h-.016c.151-.467-.182-.825-1.065-1.224-.915-.4-1.646-.336-1.77.465-.008.043-.013.066-.018.135-.068.023-.139.053-.209.064-.43.268-.662.669-.793 1.187-.13.533-.17 1.156-.205 1.869v.003c-.02.334-.17.838-.319 1.35-1.5 1.072-3.58 1.538-5.348.334a2.645 2.645 0 00-.402-.533 1.45 1.45 0 00-.275-.333c.182 0 .338-.03.465-.067a.615.615 0 00.314-.334c.108-.267 0-.697-.345-1.163-.345-.467-.931-.995-1.788-1.521-.63-.4-.986-.87-1.15-1.396-.165-.534-.143-1.085-.015-1.645.245-1.07.873-2.11 1.274-2.763.107-.065.037.135-.408.974-.396.751-1.14 2.497-.122 3.854a8.123 8.123 0 01.647-2.876c.564-1.278 1.743-3.504 1.836-5.268.048.036.217.135.289.202.218.133.38.333.59.465.21.201.477.335.876.335.039.003.075.006.11.006.412 0 .73-.134.997-.268.29-.134.52-.334.74-.4h.005c.467-.135.835-.402 1.044-.7zm2.185 8.958c.037.6.343 1.245.882 1.377.588.134 1.434-.333 1.791-.765l.211-.01c.315-.007.577.01.847.268l.003.003c.208.199.305.53.391.876.085.4.154.78.409 1.066.486.527.645.906.636 1.14l.003-.007v.018l-.003-.012c-.015.262-.185.396-.498.595-.63.401-1.746.712-2.457 1.57-.618.737-1.37 1.14-2.036 1.191-.664.053-1.237-.2-1.574-.898l-.005-.003c-.21-.4-.12-1.025.056-1.69.176-.668.428-1.344.463-1.897.037-.714.076-1.335.195-1.814.12-.465.308-.797.641-.984l.045-.022zm-10.814.049h.01c.053 0 .105.005.157.014.376.055.706.333 1.023.752l.91 1.664.003.003c.243.533.754 1.064 1.189 1.637.434.598.77 1.131.729 1.57v.006c-.057.744-.48 1.148-1.125 1.294-.645.135-1.52.002-2.395-.464-.968-.536-2.118-.469-2.857-.602-.369-.066-.61-.2-.723-.4-.11-.2-.113-.602.123-1.23v-.004l.002-.003c.117-.334.03-.752-.027-1.118-.055-.401-.083-.71.043-.94.16-.334.396-.4.69-.533.294-.135.64-.202.915-.47h.002v-.002c.256-.268.445-.601.668-.838.19-.201.38-.336.663-.336zm7.159-9.074c-.435.201-.945.535-1.488.535-.542 0-.97-.267-1.28-.466-.154-.134-.28-.268-.373-.335-.164-.134-.144-.333-.074-.333.109.016.129.134.199.2.096.066.215.2.36.333.292.2.68.467 1.167.467.485 0 1.053-.267 1.398-.466.195-.135.445-.334.648-.467.156-.136.149-.267.279-.267.128.016.034.134-.147.332a8.097 8.097 0 01-.69.468zm-1.082-1.583V5.64c-.006-.02.013-.042.029-.05.074-.043.18-.027.26.004.063 0 .16.067.15.135-.006.049-.085.066-.135.066-.055 0-.092-.043-.141-.068-.052-.018-.146-.008-.163-.065zm-.551 0c-.02.058-.113.049-.166.066-.047.025-.086.068-.14.068-.05 0-.13-.02-.136-.068-.01-.066.088-.133.15-.133.08-.031.184-.047.259-.005.019.009.036.03.03.05v.02h.003z",
    "steam": "M11.979 0C5.678 0 .511 4.86.022 11.037l6.432 2.658c.545-.371 1.203-.59 1.912-.59.063 0 .125.004.188.006l2.861-4.142V8.91c0-2.495 2.028-4.524 4.524-4.524 2.494 0 4.524 2.031 4.524 4.527s-2.03 4.525-4.524 4.525h-.105l-4.076 2.911c0 .052.004.105.004.159 0 1.875-1.515 3.396-3.39 3.396-1.635 0-3.016-1.173-3.331-2.727L.436 15.27C1.862 20.307 6.486 24 11.979 24c6.627 0 11.999-5.373 11.999-12S18.605 0 11.979 0zM7.54 18.21l-1.473-.61c.262.543.714.999 1.314 1.25 1.297.539 2.793-.076 3.332-1.375.263-.63.264-1.319.005-1.949s-.75-1.121-1.377-1.383c-.624-.26-1.29-.249-1.878-.03l1.523.63c.956.4 1.409 1.5 1.009 2.455-.397.957-1.497 1.41-2.454 1.012H7.54zm11.415-9.303c0-1.662-1.353-3.015-3.015-3.015-1.665 0-3.015 1.353-3.015 3.015 0 1.665 1.35 3.015 3.015 3.015 1.663 0 3.015-1.35 3.015-3.015zm-5.273-.005c0-1.252 1.013-2.266 2.265-2.266 1.249 0 2.266 1.014 2.266 2.266 0 1.251-1.017 2.265-2.266 2.265-1.253 0-2.265-1.014-2.265-2.265z",
    "epic": "M3.537 0C2.165 0 1.66.506 1.66 1.879V18.44a4.262 4.262 0 00.02.433c.031.3.037.59.316.92.027.033.311.245.311.245.153.075.258.13.43.2l8.335 3.491c.433.199.614.276.928.27h.002c.314.006.495-.071.928-.27l8.335-3.492c.172-.07.277-.124.43-.2 0 0 .284-.211.311-.243.28-.33.285-.621.316-.92a4.261 4.261 0 00.02-.434V1.879c0-1.373-.506-1.88-1.878-1.88zm13.366 3.11h.68c1.138 0 1.688.553 1.688 1.696v1.88h-1.374v-1.8c0-.369-.17-.54-.523-.54h-.235c-.367 0-.537.17-.537.539v5.81c0 .369.17.54.537.54h.262c.353 0 .523-.171.523-.54V8.619h1.373v2.143c0 1.144-.562 1.71-1.7 1.71h-.694c-1.138 0-1.7-.566-1.7-1.71V4.82c0-1.144.562-1.709 1.7-1.709zm-12.186.08h3.114v1.274H6.117v2.603h1.648v1.275H6.117v2.774h1.74v1.275h-3.14zm3.816 0h2.198c1.138 0 1.7.564 1.7 1.708v2.445c0 1.144-.562 1.71-1.7 1.71h-.799v3.338h-1.4zm4.53 0h1.4v9.201h-1.4zm-3.13 1.235v3.392h.575c.354 0 .523-.171.523-.54V4.965c0-.368-.17-.54-.523-.54zm-3.74 10.147a1.708 1.708 0 01.591.108 1.745 1.745 0 01.49.299l-.452.546a1.247 1.247 0 00-.308-.195.91.91 0 00-.363-.068.658.658 0 00-.28.06.703.703 0 00-.224.163.783.783 0 00-.151.243.799.799 0 00-.056.299v.008a.852.852 0 00.056.31.7.7 0 00.157.245.736.736 0 00.238.16.774.774 0 00.303.058.79.79 0 00.445-.116v-.339h-.548v-.565H7.37v1.255a2.019 2.019 0 01-.524.307 1.789 1.789 0 01-.683.123 1.642 1.642 0 01-.602-.107 1.46 1.46 0 01-.478-.3 1.371 1.371 0 01-.318-.455 1.438 1.438 0 01-.115-.58v-.008a1.426 1.426 0 01.113-.57 1.449 1.449 0 01.312-.46 1.418 1.418 0 01.474-.309 1.58 1.58 0 01.598-.111 1.708 1.708 0 01.045 0zm11.963.008a2.006 2.006 0 01.612.094 1.61 1.61 0 01.507.277l-.386.546a1.562 1.562 0 00-.39-.205 1.178 1.178 0 00-.388-.07.347.347 0 00-.208.052.154.154 0 00-.07.127v.008a.158.158 0 00.022.084.198.198 0 00.076.066.831.831 0 00.147.06c.062.02.14.04.236.061a3.389 3.389 0 01.43.122 1.292 1.292 0 01.328.17.678.678 0 01.207.24.739.739 0 01.071.337v.008a.865.865 0 01-.081.382.82.82 0 01-.229.285 1.032 1.032 0 01-.353.18 1.606 1.606 0 01-.46.061 2.16 2.16 0 01-.71-.116 1.718 1.718 0 01-.593-.346l.43-.514c.277.223.578.335.9.335a.457.457 0 00.236-.05.157.157 0 00.082-.142v-.008a.15.15 0 00-.02-.077.204.204 0 00-.073-.066.753.753 0 00-.143-.062 2.45 2.45 0 00-.233-.062 5.036 5.036 0 01-.413-.113 1.26 1.26 0 01-.331-.16.72.72 0 01-.222-.243.73.73 0 01-.082-.36v-.008a.863.863 0 01.074-.359.794.794 0 01.214-.283 1.007 1.007 0 01.34-.185 1.423 1.423 0 01.448-.066 2.006 2.006 0 01.025 0zm-9.358.025h.742l1.183 2.81h-.825l-.203-.499H8.623l-.198.498h-.81zm2.197.02h.814l.663 1.08.663-1.08h.814v2.79h-.766v-1.602l-.711 1.091h-.016l-.707-1.083v1.593h-.754zm3.469 0h2.235v.658h-1.473v.422h1.334v.61h-1.334v.442h1.493v.658h-2.255zm-5.3.897l-.315.793h.624zm-1.145 5.19h8.014l-4.09 1.348z",
    "gog": "M7.15 15.24H4.36a.4.4 0 0 0-.4.4v2c0 .21.18.4.4.4h2.8v1.32h-3.5c-.56 0-1.02-.46-1.02-1.03v-3.39c0-.56.46-1.02 1.03-1.02h3.48v1.32zM8.16 11.54c0 .58-.47 1.05-1.05 1.05H2.63v-1.35h3.78a.4.4 0 0 0 .4-.4V6.39a.4.4 0 0 0-.4-.4H4.39a.4.4 0 0 0-.41.4v2.02c0 .23.18.4.4.4H6v1.35H3.68c-.58 0-1.05-.46-1.05-1.04V5.68c0-.57.47-1.04 1.05-1.04H7.1c.58 0 1.05.47 1.05 1.04v5.86zM21.36 19.36h-1.32v-4.12h-.93a.4.4 0 0 0-.4.4v3.72h-1.33v-4.12h-.93a.4.4 0 0 0-.4.4v3.72h-1.33v-4.42c0-.56.46-1.02 1.03-1.02h5.61v5.44zM21.37 11.54c0 .58-.47 1.05-1.05 1.05h-4.48v-1.35h3.78a.4.4 0 0 0 .4-.4V6.39a.4.4 0 0 0-.4-.4h-2.03a.4.4 0 0 0-.4.4v2.02c0 .23.18.4.4.4h1.62v1.35H16.9c-.58 0-1.05-.46-1.05-1.04V5.68c0-.57.47-1.04 1.05-1.04h3.43c.58 0 1.05.47 1.05 1.04v5.86zM13.72 4.64h-3.44c-.58 0-1.04.47-1.04 1.04v3.44c0 .58.46 1.04 1.04 1.04h3.44c.57 0 1.04-.46 1.04-1.04V5.68c0-.57-.47-1.04-1.04-1.04m-.3 1.75v2.02a.4.4 0 0 1-.4.4h-2.03a.4.4 0 0 1-.4-.4V6.4c0-.22.17-.4.4-.4H13c.23 0 .4.18.4.4zM12.63 13.92H9.24c-.57 0-1.03.46-1.03 1.02v3.39c0 .57.46 1.03 1.03 1.03h3.39c.57 0 1.03-.46 1.03-1.03v-3.39c0-.56-.46-1.02-1.03-1.02m-.3 1.72v2a.4.4 0 0 1-.4.4v-.01H9.94a.4.4 0 0 1-.4-.4v-1.99c0-.22.18-.4.4-.4h2c.22 0 .4.18.4.4zM23.49 1.1a1.74 1.74 0 0 0-1.24-.52H1.75A1.74 1.74 0 0 0 0 2.33v19.34a1.74 1.74 0 0 0 1.75 1.75h20.5A1.74 1.74 0 0 0 24 21.67V2.33c0-.48-.2-.92-.51-1.24m0 20.58a1.23 1.23 0 0 1-1.24 1.24H1.75A1.23 1.23 0 0 1 .5 21.67V2.33a1.23 1.23 0 0 1 1.24-1.24h20.5a1.24 1.24 0 0 1 1.24 1.24v19.34z",
    "itch": "M3.13 1.338C2.08 1.96.02 4.328 0 4.95v1.03c0 1.303 1.22 2.45 2.325 2.45 1.33 0 2.436-1.102 2.436-2.41 0 1.308 1.07 2.41 2.4 2.41 1.328 0 2.362-1.102 2.362-2.41 0 1.308 1.137 2.41 2.466 2.41h.024c1.33 0 2.466-1.102 2.466-2.41 0 1.308 1.034 2.41 2.363 2.41 1.33 0 2.4-1.102 2.4-2.41 0 1.308 1.106 2.41 2.435 2.41C22.78 8.43 24 7.282 24 5.98V4.95c-.02-.62-2.082-2.99-3.13-3.612-3.253-.114-5.508-.134-8.87-.133-3.362 0-7.945.053-8.87.133zm6.376 6.477a2.74 2.74 0 0 1-.468.602c-.5.49-1.19.795-1.947.795a2.786 2.786 0 0 1-1.95-.795c-.182-.178-.32-.37-.446-.59-.127.222-.303.412-.486.59a2.788 2.788 0 0 1-1.95.795c-.092 0-.187-.025-.264-.052-.107 1.113-.152 2.176-.168 2.95v.005l-.006 1.167c.02 2.334-.23 7.564 1.03 8.85 1.952.454 5.545.662 9.15.663 3.605 0 7.198-.21 9.15-.664 1.26-1.284 1.01-6.514 1.03-8.848l-.006-1.167v-.004c-.016-.775-.06-1.838-.168-2.95-.077.026-.172.052-.263.052a2.788 2.788 0 0 1-1.95-.795c-.184-.178-.36-.368-.486-.59-.127.22-.265.412-.447.59a2.786 2.786 0 0 1-1.95.794c-.76 0-1.446-.303-1.948-.793a2.74 2.74 0 0 1-.468-.602 2.738 2.738 0 0 1-.463.602 2.787 2.787 0 0 1-1.95.794h-.16a2.787 2.787 0 0 1-1.95-.793 2.738 2.738 0 0 1-.464-.602zm-2.004 2.59v.002c.795.002 1.5 0 2.373.953.687-.072 1.406-.108 2.125-.107.72 0 1.438.035 2.125.107.873-.953 1.578-.95 2.372-.953.376 0 1.876 0 2.92 2.934l1.123 4.028c.832 2.995-.266 3.068-1.636 3.07-2.03-.075-3.156-1.55-3.156-3.025-1.124.184-2.436.276-3.748.277-1.312 0-2.624-.093-3.748-.277 0 1.475-1.125 2.95-3.156 3.026-1.37-.004-2.468-.077-1.636-3.072l1.122-4.027c1.045-2.934 2.545-2.934 2.92-2.934zM12 12.714c-.002.002-2.14 1.964-2.523 2.662l1.4-.056v1.22c0 .056.56.033 1.123.007.562.026 1.124.05 1.124-.008v-1.22l1.4.055C14.138 14.677 12 12.713 12 12.713z",
    "deck": "M8.999 0v4.309c4.242 0 7.694 3.45 7.694 7.691s-3.452 7.691-7.694 7.691V24c6.617 0 12-5.383 12-12s-5.383-12-12-12Zm0 6.011c-3.313 0-6 2.687-5.998 6a5.999 5.999 0 1 0 5.998-6z",
}
BRAND_KIND = {"windows": "windows", "win": "windows", "mac": "mac", "macos": "mac", "linux": "linux",
              "steam": "steam", "epic": "epic", "gog": "gog", "itch": "itch", "itch.io": "itch", "deck": "deck",
              "epic games": "epic"}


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


def brand_button(b, kind, size=16, color="#E8EAF0"):
    """زر بشعار منصة: مسافة بين الشعار والاسم، والأسماء اللاتينية (Steam، itch.io) يأتي شعارها يسارها كما تُكتب."""
    b.setIcon(brand_icon(kind, color, size))
    b.setIconSize(QtCore.QSize(size, size))
    t = b.text().strip()
    if t and not re.search(r"[\u0600-\u06FF]", t):
        b.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    b.setText("  " + t)  # Qt لا يترك مسافة بين أيقونة الزر ونصه
    return b


def brand_chip(text, kind=None):
    """رقاقة باسم المنصة وشعارها الرسمي (مثل «Steam» في لوحة معلومات GameHub)؛ بلا شعار إن لم تكن منصة معروفة."""
    d = BRAND_KIND.get(str(kind or text or "").strip().lower())
    if not d:
        return label(text, "chipOut")
    w = QtWidgets.QToolButton()
    w.setObjectName("chipBrand")
    w.setText(text)
    w.setIcon(brand_icon(d, "#C9CDD6", 14))
    w.setIconSize(QtCore.QSize(14, 14))
    w.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    w.setLayoutDirection(Qt.LayoutDirection.LeftToRight)  # الشعار يسار الاسم اللاتيني
    w.setText(" " + text)
    w.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    return w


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
        canvas.fill(QtGui.QColor(colors.get("panel", "#1E1E20")))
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
        c = QtGui.QColor(colors.get("panel", "#1E1E20"))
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
    (QToolButton يوسّط المحتوى فتتبعثر الأيقونات)، ونص ثانوي خافت في آخر السطر (suffix: نص أو دالة)."""
    suffixClicked = QtCore.Signal()

    def __init__(self):
        super().__init__()
        self.suffix = None

    def _suffix(self):
        s = self.suffix() if callable(self.suffix) else self.suffix
        return s or ""

    def _font(self, px, bold=False):
        """خط الشريط الممدد: الأسماء 14 والنص الثانوي 12 (خط الأزرار 11 مقاس الأسماء القصيرة تحت الأيقونات)."""
        f = QtGui.QFont(self.font())
        f.setPixelSize(px)
        f.setBold(bold)
        return f

    def _suffix_rect(self):
        fm = QtGui.QFontMetrics(self._font(12))
        w = fm.horizontalAdvance(self._suffix()) + 4
        r = self.rect().adjusted(12, 0, -12, 0)
        return QtCore.QRect(r.left(), 0, w, self.height()) if self.isRightToLeft() \
            else QtCore.QRect(r.right() - w + 1, 0, w, self.height())

    def mouseReleaseEvent(self, e):
        if self._suffix() and self.text().strip() and getattr(self, "suffix_clickable", False) \
                and self._suffix_rect().contains(e.position().toPoint()):
            self.setDown(False)
            self.suffixClicked.emit()
            return
        super().mouseReleaseEvent(e)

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
            box = 24  # الأيقونة في مربع ثابت: تكبر عند التمرير دون أن يتحرك النص
            isz = self.iconSize()
            bx = r.right() - box + 1 if rtl else r.left()
            p.drawPixmap(bx + (box - isz.width()) // 2, (self.height() - isz.height()) // 2, icon.pixmap(isz))
            hot = self.isChecked() or self.underMouse()
            f = self._font(14, self.isChecked())
            p.setFont(f)
            suf = self._suffix()
            sw = QtGui.QFontMetrics(self._font(12)).horizontalAdvance(suf) + 10 if suf else 0
            tw = r.width() - box - 12 - sw
            tr = QtCore.QRect(r.left() + sw, 0, tw, self.height()) if rtl \
                else QtCore.QRect(r.left() + box + 12, 0, tw, self.height())
            p.setPen(QtGui.QColor(colors.get(self.property("textColor") or ("text" if hot else "muted"), "#C9CDD6")))
            # AlignAbsolute: بدونه يعكس Qt «يمين» إلى يسار في واجهة من اليمين لليسار
            al = (Qt.AlignmentFlag.AlignRight if rtl else Qt.AlignmentFlag.AlignLeft) | Qt.AlignmentFlag.AlignVCenter \
                | Qt.AlignmentFlag.AlignAbsolute
            p.drawText(tr, int(al), QtGui.QFontMetrics(f).elidedText(txt, Qt.TextElideMode.ElideRight, tw))
            if suf:
                p.setFont(self._font(12))
                p.setPen(QtGui.QColor(colors.get("muted", "#8A90A0")))
                so = QtGui.QTextOption(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignHCenter)
                so.setTextDirection(Qt.LayoutDirection.LeftToRight)  # ⌘K و v5.95 بترتيبهما (كان يظهر K⌘)
                p.drawText(QtCore.QRectF(self._suffix_rect()), suf, so)
            p.end()
        except RuntimeError:
            pass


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
        self.an.setDuration(120)

    def show_for(self, btn, text, side):
        par = self.parentWidget()
        self.text = text
        f = self.font()
        f.setPixelSize(14)
        f.setBold(True)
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
        c = QtGui.QColor(colors.get("panel2", "#2A2A2D"))
        c.setAlpha(240)
        p.fillPath(path, c)
        p.setPen(QtGui.QPen(QtGui.QColor(255, 255, 255, 30), 1.0))
        p.drawPath(path)
        p.setPen(QtGui.QColor(colors.get("text", "#E8EAF0")))
        p.drawText(body, int(Qt.AlignmentFlag.AlignCenter), self.text)
        p.end()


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
    ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
    ic.setPixmap(make_icon(icon, colors.get("muted", "#8E939A"), s // 2).pixmap(s // 2, s // 2))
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
            self.bg = blur_pixmap(self.host.grab(rect), rect.width(), rect.height())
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
        c = QtGui.QColor(colors.get("panel", "#1E1E20"))
        c.setAlpha(165)
        p.fillPath(path, c)
        p.setClipping(False)
        pen = QtGui.QPen(QtGui.QColor(255, 255, 255, 34))
        pen.setWidthF(1.0)
        p.setPen(pen)
        p.drawPath(path)
        p.end()


class RailExpander(QtCore.QObject):
    """الشريط الجانبي فوق الصفحات: أيقونات فقط، ويتمدد بأسماء الأقسام عند الوقوف عليه (مثل GameHub)
    بدون أن تتحرك الصفحة تحته. ph: مكانه الثابت في التخطيط، side: الشريط نفسه (ابن النافذة)."""
    def __init__(self, ph, side, rail, layout, buttons, collapsed=70, expanded=240):
        super().__init__(side)
        self.ph, self.side, self.rail, self.lay, self.buttons = ph, side, rail, layout, buttons
        self.collapsed, self.expanded, self.w, self.on = collapsed, expanded, collapsed, False
        self.anim = None
        self.rail_btn_ref = None  # زر الطي (في رأس الشريط): يصغر مع الأزرار حين يضيق الطول
        self.pinned = False  # ممدد بزر «توسيع الشريط»: يزيح الصفحة بدل أن يطفو فوقها
        self.hover = bool(cfg.get("rail_hover", False))  # التمدد بالوقوف عليه اختياري (من الإعدادات)
        self.on_pin = None
        self.on_labels = None  # (ممدد؟) ← رأس الشريط: اسم البرنامج وزر الطي بجانب الشعار أو تحته
        self.on_fit = None  # (عرض المحتوى، مضغوط طولاً؟) ← رأس الشريط ورقم الإصدار يتكيّفان مع المساحة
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
            avail_w = self.rail.width() - 2 - m.left() - m.right()
            rows = [b for b, _t in self.buttons if isinstance(b, RailButton) and b.isVisible()]
            if self.on and avail_w > 60:
                w = min(self.row_width(), avail_w)
                for b in rows:
                    if b.width() != w:
                        b.setFixedWidth(w)
            # الطول: الأزرار تصغر (حتى 34) إلى أن يتسع كل شيء
            for b in rows:
                b.setFixedHeight(44)
            if not self.on and self.rail_btn_ref is not None:
                self.rail_btn_ref.setFixedHeight(44)
            self.on_fit and self.on_fit(avail_w, False)
            need = self.lay.minimumSize().height()
            have = self.rail.height() - 2
            tight = False
            if have > 100 and need > have and rows:
                tight = True
                self.on_fit and self.on_fit(avail_w, True)  # يخفي رقم الإصدار المنفصل أولاً
                need = self.lay.minimumSize().height()
                if need > have:
                    n = len(rows) + (0 if self.on or self.rail_btn_ref is None else 1)
                    h = max(34, 44 - -(-(need - have) // n))
                    for b in rows:
                        b.setFixedHeight(h)
                    if not self.on and self.rail_btn_ref is not None:
                        self.rail_btn_ref.setFixedHeight(h)
            return tight
        except RuntimeError:
            return False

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
        return self.expanded - 16 - 2 - m.left() - m.right()

    def _labels(self, on):
        if on:
            self.lay.setContentsMargins(12, 14, 12, 12)
        for b, txt in self.buttons:
            try:
                if b.property("noLabel"):
                    continue
                if on:
                    b.setText("  " + txt)
                    b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                    if isinstance(b, RailButton):
                        b.setFixedSize(self.row_width(), 44)
                        self.lay.setAlignment(b, Qt.AlignmentFlag.AlignHCenter)
                    else:
                        b.setFixedSize(min(self.row_width(), max(44, b.sizeHint().width() + 14)), 44)
                        self.lay.setAlignment(b, Qt.AlignmentFlag.AlignLeft)  # بداية السطر (اليمين بالعربية)
                else:
                    b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
                    b.setText("")
                    b.setFixedSize(44, 44)
                    self.lay.setAlignment(b, Qt.AlignmentFlag.AlignHCenter)
            except RuntimeError:
                pass
        if not on:
            self.lay.setContentsMargins(5, 14, 5, 12)
        if self.on_labels:
            self.on_labels(on)
        QtCore.QTimer.singleShot(0, self.fit)

    def set_pinned(self, on, animate=True):
        """زر «توسيع الشريط»: ممدد دائماً ويأخذ مكانه في الصفحة، أو أيقونات فقط."""
        self.pinned = bool(on)
        self.timer.stop()
        try:
            self.ph.setFixedWidth(self.expanded if on else self.collapsed)
        except RuntimeError:
            return
        self.set_expanded(on, animate=animate)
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
        an.setDuration(200 if on else 170)
        an.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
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
        path.addRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setClipPath(path)
        rtl = self.isRightToLeft()
        if self.pct >= 0:  # الجزء المنجز يمتلئ من بداية السطر (اليمين بالعربية)
            w = r.width() * max(0.0, min(1.0, self.pct))
            p.fillRect(QtCore.QRectF(r.right() - w if rtl else r.left(), r.top(), w, r.height()),
                       QtGui.QColor(255, 255, 255, 70))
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
        # الرقم نهائي من البداية (كان يظهر «18%» بجانب «معرّبة بالكامل»)، والحلقة وحدها تمتلئ بحركة
        p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter), "%d%%" % int(round(self.pct)))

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
        self._swept = False

    def showEvent(self, e):
        super().showEvent(e)
        if not self._swept:  # الحركة تبدأ حين يظهر فعلاً (كانت تبدأ مخفياً فيُرى الفاصل عالقاً قرب الحافة)
            self._swept = True
            QtCore.QTimer.singleShot(400, lambda: self.sweep())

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

