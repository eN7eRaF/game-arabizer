# @arabizer-part indent=4
# ================= صف «آخر ما لعبت»: لعبة كبيرة ثم أغلفة، سطر واحد يُمرَّر أفقياً =================
class RecentDelegate(LibDelegate):
    """أول لعبة بصورتها الكبيرة، وعليها اسمها وخط تعريبها وزرّاها. وبعدها أغلفة طولية. وتحت كل لعبة سبب ظهورها ووقته."""
    ICONS = {"play": "play", "install": "download", "arabic": "translate"}

    def __init__(self, grid):
        super().__init__(grid)
        self.marks = {}

    def art_rect(self, cell):
        return QtCore.QRect(cell.x() + self.grid.GAP // 2, cell.y() + 2, cell.width() - self.grid.GAP, self.grid.tall())

    def sizeHint(self, opt, idx):
        return self.grid.cell(idx.row())

    def text_h(self):
        return QtGui.QFontMetrics(self.fonts()[1]).height() + 12

    def title_font(self):
        f = QtGui.QFont(self.grid.font())
        f.setPixelSize(26 if BIGMODE["on"] else 16 if self.grid.small else 20)
        f.setWeight(QtGui.QFont.Weight.DemiBold)
        return f

    def hero_btns(self, card, cell):
        """زرّا اللعبة الأولى: [(مكانه، نصه، شكله، ما يفعله)] من اليمين."""
        a, small, big = self.art_rect(cell), self.grid.small, BIGMODE["on"]
        play = None if not card.running() and not card.can_play() else \
            ("قيد التشغيل", "off", card.open) if card.running() else \
            ("العب معرّبة" if card.arabic() else "العب", "play", card.play)
        out, h, right = [], 32 if small else 48 if big else 40, a.right() - 19
        f = QtGui.QFont(self.grid.font())
        f.setPixelSize(17 if big else 14)
        f.setWeight(QtGui.QFont.Weight.DemiBold)
        fm = QtGui.QFontMetrics(f)
        for b in (play, None if small else card.next_step()):
            if b:
                w = fm.horizontalAdvance(b[0]) + (52 if b[1] == "play" else 32)
                out.append((QtCore.QRect(right - w, a.bottom() - h - (11 if small else 17), w, h),) + b)
                right -= w + 10
        return out, f

    def hit(self, card, cell, pos, quick):
        if self.grid.first(card):
            return next((b[3] for b in self.hero_btns(card, cell)[0] if b[0].contains(pos)), card.open)
        return super().hit(card, cell, pos, quick)

    def paint(self, p, opt, idx):
        card = self.grid.card(idx)
        if card is None:
            return
        if not self.grid.first(card):
            super().paint(p, opt, idx)
            return
        g, a = self.grid, self.art_rect(opt.rect)
        r, on, over = QtCore.QRectF(a), g.is_current(idx), g.hover == idx.row()
        p.save()
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        self.paint_art(p, card, a, 0.0, time.time())
        clip = QtGui.QPainterPath()
        clip.addRoundedRect(r, 12, 12)
        gr = QtGui.QLinearGradient(0, r.top(), 0, r.bottom())
        for at, al in ((0.2, 0), (0.6, 120), (1, 225)):
            gr.setColorAt(at, QtGui.QColor(0, 0, 0, al))
        p.fillPath(clip, gr)
        btns, bf = self.hero_btns(card, opt.rect)
        foot = (btns[0][0].top() if btns else a.bottom() - 6) - 12
        _t, _tone, ratio, grey = card.state()
        if ratio is not None and ratio < 1 and not g.small:
            self.paint_line(p, card, QtCore.QRectF(a.right() - 19 - 260, foot - 3, 260, 3), (ratio, grey))
            foot -= 14
        f = self.title_font()
        fm = QtGui.QFontMetrics(f)
        text = two_lines(card.name, fm, a.width() - 40)
        text = fm.elidedText(card.name, Qt.TextElideMode.ElideRight, a.width() - 40) if g.small else text
        h = fm.height() * (text.count("\n") + 1)
        p.setFont(f)
        p.setPen(QtGui.QColor("white"))
        p.drawText(QtCore.QRect(a.x() + 20, foot - h, a.width() - 40, h), int(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignBottom), text)
        for box, t, kind, _do in btns:
            self.paint_hero_btn(p, box, t, kind, bf)
        if card.badge():
            sf = self.fonts()[1]
            self.paint_pill(p, card.badge(), None, a.y() + 10, sf, colors["okbg"], colors["ok"], a.right() - 9)
        if on or over:
            p.setPen(QtGui.QPen(QtGui.QColor(colors["accent"]) if on else QtGui.QColor(255, 255, 255, 170),
                                (4 if BIGMODE["on"] else 2) if on else 1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 12, 12)
        self.paint_text(p, card, a, *self.fonts())
        p.restore()

    def paint_hero_btn(self, p, r, text, kind, f):
        gold = kind == "play"
        p.setPen(Qt.PenStyle.NoPen if gold else QtGui.QPen(QtGui.QColor(255, 255, 255, 60), 1))
        p.setBrush(QtGui.QColor(colors["accent"]) if gold else QtGui.QColor(28, 29, 31, 190))
        p.drawRoundedRect(QtCore.QRectF(r).adjusted(0.5, 0.5, -0.5, -0.5), 12, 12)
        fg = QtGui.QColor(colors["on_accent"] if gold else "#EBEBEB")
        p.setFont(f)
        p.setPen(fg)
        p.drawText(r.adjusted(0, 0, -20 if gold else 0, 0), int(Qt.AlignmentFlag.AlignCenter), text)
        if gold:
            c = QtCore.QPointF(r.right() - 20, r.center().y() + 0.5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(fg)
            p.drawPolygon(QtGui.QPolygonF([QtCore.QPointF(c.x() - 5, c.y() - 6), QtCore.QPointF(c.x() - 5, c.y() + 6),
                                           QtCore.QPointF(c.x() + 6, c.y())]))

    def paint_text(self, p, card, a, nf, sf):
        """سبب ظهورها ووقته، بأيقونته."""
        why, t = self.grid.why[card.key]
        text = lib_recent_text(why, t, short=self.grid.small)
        fm, y = QtGui.QFontMetrics(sf), a.bottom() + 9
        slot = (why, colors["muted"], self.grid.devicePixelRatioF())
        if slot not in self.marks:
            self.marks[slot] = make_icon(self.ICONS[why], colors["muted"], 28).pixmap(QtCore.QSize(14, 14), slot[2])
        p.drawPixmap(QtCore.QRect(a.right() - 13, y + (fm.height() - 14) // 2, 14, 14), self.marks[slot])
        p.setFont(sf)
        p.setPen(QtGui.QColor(colors["muted"]))
        p.drawText(QtCore.QRect(a.x(), y, a.width() - 20, fm.height()), int(
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute),
            fm.elidedText(text, Qt.TextElideMode.ElideRight, a.width() - 20))


class RecentGrid(LibGrid):
    """الصف: خانات بعرضين مختلفين في سطر واحد، يتحرك أفقياً. بقية ما تفعله البطاقة من LibGrid."""
    def __init__(self, main, moved):
        self.small, self.why = False, {}
        super().__init__(main)
        self.setViewMode(QtWidgets.QListView.ViewMode.ListMode)
        self.setFlow(QtWidgets.QListView.Flow.LeftToRight)
        self.setWrapping(False)
        self.setUniformItemSizes(False)
        self.setHorizontalScrollMode(QtWidgets.QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setGridSize(QtCore.QSize())
        QtWidgets.QScroller.grabGesture(self.viewport(), QtWidgets.QScroller.ScrollerGestureType.TouchGesture)
        self.slide = QtCore.QPropertyAnimation(self.horizontalScrollBar(), b"value", self)
        self.slide.setDuration(DS_MOTION["page"])
        self.slide.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
        self.horizontalScrollBar().valueChanged.connect(lambda *_: moved())
        self.horizontalScrollBar().rangeChanged.connect(lambda *_: moved())

    def set_view(self, view, size):
        """الصف بشكله في كل أشكال العرض، ويصغر في «قائمة» و«مضغوط»."""
        super().set_view("cover", LIB_SIZE)
        self.small = view in ("list", "mini")
        if not isinstance(self.dele, RecentDelegate):
            self.deles = (RecentDelegate(self),) * 2
            self.dele = self.deles[0]
            self.setItemDelegate(self.dele)

    def first(self, card):
        return bool(self.cards) and self.cards[0] is card

    def art(self, card, a):
        kind = "hero" if self.first(card) else False
        return self.main.covers.get(card, a.width(), a.height(), self.devicePixelRatioF(), kind)

    def tall(self):
        return (190 if self.small else 270) if BIGMODE["on"] else 150 if self.small else 236

    def cell(self, i):
        h = self.tall()
        w = round(h * 2 / 3) if i else round(min(h * 2.246, max(h * 1.4, self.main.lib_scroll.viewport().width() * 0.64)))
        return QtCore.QSize(w + self.GAP, h + self.dele.text_h() + 4)

    def relayout(self, avail):
        self.scheduleDelayedItemsLayout()
        return self.cell(0).height()

    def step(self, d):
        """سهم: ما بعد الظاهر الآن. d: ‎+1 التالي (يساراً)."""
        bar = self.horizontalScrollBar()
        self.go(bar.value() + d * int(self.viewport().width() * 0.8))

    def go(self, x):
        bar = self.horizontalScrollBar()
        self.slide.stop()
        self.slide.setStartValue(bar.value())
        self.slide.setEndValue(max(0, min(x, bar.maximum())))
        self.slide.start()

    def wheelEvent(self, ev):
        """إصبعان يميناً ويساراً، أو Shift مع العجلة: الصف. وفوق وتحت: الصفحة."""
        dx = ev.pixelDelta().x() or ev.angleDelta().x()
        if ev.modifiers() & Qt.KeyboardModifier.ShiftModifier and not dx:
            dx = ev.angleDelta().y()
        if not dx or abs(dx) <= abs(ev.angleDelta().y()) and not ev.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            ev.ignore()
            return
        self.slide.stop()
        bar = self.horizontalScrollBar()
        bar.setValue(bar.value() + dx)
        ev.accept()

    def scrollTo(self, idx, hint=QtWidgets.QAbstractItemView.ScrollHint.EnsureVisible):
        """التحديد يظهر كاملاً في الصف، والصف يظهر في الصفحة."""
        if not idx.isValid():
            return
        r, w, bar = self.visualRect(idx), self.viewport().width(), self.horizontalScrollBar()
        over = max(0, -r.left()) or min(0, w - 1 - r.right())  # الموجب: مخفية يساراً، وهو «بعد» بالعربية
        if over:
            self.go(bar.value() + over)
        super().scrollTo(idx, hint)


class RecentRow(QtWidgets.QWidget):
    """عنوان الصف وسهماه و⋮ («إخفاء الصف»)، وتحتها الصف."""
    def __init__(self, main):
        super().__init__()
        self.main = main
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(12)
        h = QtWidgets.QHBoxLayout()
        h.setSpacing(6)
        h.addWidget(label("آخر ما لعبت", "secTitle"))
        h.addStretch(1)
        self.more = button("", "rowIcon", self.menu, "خيارات الصف")
        self.prev = button("", "rowIcon", lambda: self.grid.step(-1), "السابق")
        self.next = button("", "rowIcon", lambda: self.grid.step(1), "التالي")
        for b, t in ((self.more, "خيارات صف «آخر ما لعبت»"), (self.prev, "السابق"), (self.next, "التالي")):
            b.setAccessibleName(t)
            h.addWidget(b)
        v.addLayout(h)
        self.grid = RecentGrid(main, self.sync)
        self.host = StoreGridHost(self.grid)
        v.addWidget(self.host)
        self.icons()

    def icons(self):
        for b, n in ((self.more, "dots"), (self.prev, "back"), (self.next, "next")):
            b.setIcon(make_icon(n, colors["muted"], 18))

    def sync(self):
        """السهمان يختفيان حين يتسع السطر لكل الألعاب، ويخفت الذي بلغ طرفه."""
        bar = self.grid.horizontalScrollBar()
        for b, on in ((self.prev, bar.value() > 0), (self.next, bar.value() < bar.maximum())):
            b.setVisible(bar.maximum() > 0)
            b.setEnabled(on)

    def menu(self):
        m = QtWidgets.QMenu(self)
        m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        m.addAction("إخفاء الصف", lambda: self.main.lib_recent_show(False))
        m.popup(self.more.mapToGlobal(QtCore.QPoint(0, self.more.height() + 6)))

    def fill(self, rows):
        """rows: [(GameCard، السبب، وقته)]."""
        self.grid.why = {c.key: (why, t) for c, why, t in rows}
        self.grid.fill([c for c, _w, _t in rows])
        self.host.fit()
        self.setVisible(bool(rows))
        self.sync()

    def set_view(self, view, size):
        self.grid.set_view(view, size)
        self.host.fit()
        self.grid.viewport().update()
