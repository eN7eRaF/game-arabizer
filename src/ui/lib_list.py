# @arabizer-part indent=4
# ================= القائمة: سطر لكل لعبة، وعناوين أعمدتها ترتّب المكتبة =================
class LibListDelegate(LibDelegate):
    """سطر: صورة صغيرة، ثم الاسم، والتعريب بخطه، والمنصة، ووقت اللعب، وآخر مرة، وزر، و⋮."""
    def col(self, cell, k, h=None):
        x, w = self.grid.cols(cell.width(), cell.height()).get(k, (0, 0))
        r = QtCore.QRect(cell.x() + x, cell.y(), w, cell.height())
        return r if h is None else QtCore.QRect(r.x(), r.center().y() - h // 2 + 1, w, h)

    def art_rect(self, cell):
        r = self.col(cell, "img")
        return QtCore.QRect(r.x(), cell.y() + 7, r.width(), cell.height() - 14)

    def btn_geo(self, card, cell, active):
        b = card.row_button()
        return (self.col(cell, "btn", min(50 if BIGMODE["on"] else 36, cell.height() - 8)),) + b if b else None

    def hit(self, card, cell, pos, quick):
        if self.col(cell, "more").adjusted(-6, 0, 6, 0).contains(pos):
            return lambda: self.grid.menu(pos, self.grid.indexAt(pos))
        b = self.btn_geo(card, cell, True)
        return card.row_press if b and b[2] != "off" and b[0].contains(pos) else card.open

    def text_h(self):
        return 0

    def paint(self, p, opt, idx):
        g = self.grid
        card = g.card(idx)
        if card is None:
            return
        cell, a = opt.rect, self.art_rect(opt.rect)
        on, over = g.is_current(idx), g.hover == idx.row()
        p.save()
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        if on or over:
            p.setPen(QtGui.QPen(QtGui.QColor(colors["accent"]), 4 if BIGMODE["on"] else 2) if on else Qt.PenStyle.NoPen)
            p.setBrush(QtGui.QColor(colors["panel"]))
            p.drawRoundedRect(QtCore.QRectF(cell).adjusted(1, 1, -1, -1), 10, 10)
        self.paint_art(p, card, a, 0.0, time.time())
        big, far = cell.height() >= 72, BIGMODE["on"]
        nf, sf = QtGui.QFont(g.font()), QtGui.QFont(g.font())
        nf.setPixelSize(22 if far else 16 if big else 14)
        nf.setWeight(QtGui.QFont.Weight.Medium)
        sf.setPixelSize(17 if far else 14 if big else 13)
        fm = QtGui.QFontMetrics(sf)

        def put(k, text, tone="muted", font=sf, room=0):
            r = self.col(cell, k)
            if r.width():
                p.setFont(font)
                p.setPen(QtGui.QColor(colors.get(tone) or colors["muted"]))
                p.drawText(r.adjusted(room, 0, 0, 0), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight |
                                                          Qt.AlignmentFlag.AlignAbsolute),
                           QtGui.QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideRight, r.width() - room))
        badge = card.badge().replace("  ", " ")
        bw = fm.horizontalAdvance(badge) + 12 if badge else 0
        put("name", card.name, "text", nf, bw)
        if badge:
            nw = min(QtGui.QFontMetrics(nf).horizontalAdvance(card.name), self.col(cell, "name").width() - bw)
            p.setFont(sf)
            p.setPen(QtGui.QColor(colors["ok"]))
            p.drawText(self.col(cell, "name").adjusted(0, 0, -nw - 12, 0), int(
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute), badge)
        txt, tone, ratio, grey = card.state()
        if card.running():
            txt, tone = "قيد التشغيل", "accent"
        r = self.col(cell, "state")
        p.setFont(sf)
        p.setPen(QtGui.QColor(colors.get(tone) or colors["muted"]))
        y = cell.center().y() - (fm.height() + 7 if ratio is not None else fm.height()) // 2
        p.drawText(QtCore.QRect(r.x(), y, r.width(), fm.height()), int(
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute),
            fm.elidedText("\u200f" + txt, Qt.TextElideMode.ElideRight, r.width()))
        if ratio is not None:
            lw = min(r.width(), 120)
            self.paint_line(p, card, QtCore.QRectF(r.right() + 1 - lw, y + fm.height() + 4, lw, 3), (ratio, grey))
        put("side", card.side())
        put("time", fmt_playtime(card.played()) or "—", "muted" if card.played() >= 60 else "faint")
        put("last", fmt_ago(card.last()) or "—", "muted" if card.last() else "faint")
        b = self.btn_geo(card, cell, on or over)
        if b:
            self.paint_row_btn(p, *b, hot=on or over)
        c = self.col(cell, "more").center()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QtGui.QColor(colors["text" if on or over else "muted"]))
        for dy in (-6, 0, 6):
            p.drawEllipse(QtCore.QPointF(c.x(), c.y() + dy + 0.5), 1.6, 1.6)
        p.restore()

    def paint_row_btn(self, p, r, text, kind, hot):
        full = hot and kind in ("play", "accent")
        fg = colors["on_accent"] if full else colors["faint"] if kind == "off" else colors["text"]
        p.setPen(Qt.PenStyle.NoPen if full or kind == "off" else QtGui.QPen(QtGui.QColor(colors["border2"]), 1))
        p.setBrush(QtGui.QColor(colors["accent"]) if full else Qt.BrushStyle.NoBrush if kind == "off" else
                   QtGui.QColor(colors["panel"]))
        p.drawRoundedRect(QtCore.QRectF(r).adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)
        f = QtGui.QFont(self.grid.font())
        f.setPixelSize(17 if BIGMODE["on"] else 13)
        f.setWeight(QtGui.QFont.Weight.Medium)
        p.setFont(f)
        p.setPen(QtGui.QColor(fg))
        fm, tri = QtGui.QFontMetrics(f), 16 if kind == "play" else 0
        text = fm.elidedText(text, Qt.TextElideMode.ElideRight, r.width() - 12 - tri)
        p.drawText(r.adjusted(0, 0, -tri, 0), int(Qt.AlignmentFlag.AlignCenter), text)
        if tri:
            c = QtCore.QPointF(r.center().x() - tri / 2 + fm.horizontalAdvance(text) / 2 + 12, r.center().y() + 0.5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QtGui.QColor(fg))
            p.drawPolygon(QtGui.QPolygonF([QtCore.QPointF(c.x() - 4, c.y() - 5), QtCore.QPointF(c.x() - 4, c.y() + 5),
                                           QtCore.QPointF(c.x() + 5, c.y())]))


class LibHead(QtWidgets.QWidget):
    """عناوين أعمدة القائمة. ضغطة ترتّب بالعمود، وثانية تعكس الترتيب. تختفي في النافذة الضيقة: الترتيب من ⋮."""
    COLS = (("name", "الاسم", 1), ("state", "التعريب", 5), ("side", "المنصة", 4), ("time", "وقت اللعب", 2), ("last", "آخر مرة", 6))

    def __init__(self, main):
        super().__init__()
        self.main, self.btns = main, {}
        self.setFixedHeight(30)
        for k, t, sort in self.COLS:
            b = QtWidgets.QPushButton(t, self)
            b.setObjectName("colHead")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, s=sort: self.main.lib_col_sort(s))
            self.btns[k] = (b, t, sort)

    def sync(self):
        g = self.main.grids[0] if self.main.grids else None
        k = 1.3 if BIGMODE["on"] else 1.0
        self.setFixedHeight(int(30 * k))
        on = g is not None and g.view == "list" and self.parentWidget().width() >= 780 * k
        self.setVisible(on)  # قبل القياس: الظهور يغيّر العرض
        cols = g.cols(self.width(), g.cell_h(0)) if on and self.width() >= 760 * k else {}
        for c, (b, t, sort) in self.btns.items():
            on = sort == self.main.lib_sort
            b.setText(t + ("  ▴" if self.main.lib_rev else "  ▾") if on else t)
            if b.property("on") != on:
                b.setProperty("on", on)
                repolish(b)
            b.setAccessibleName("رتّب حسب %s%s" % (t, "، الترتيب الحالي" if on else ""))
            x, w = cols.get(c, (0, 0))
            bw = min(w, b.sizeHint().width())
            b.setGeometry(x + w - bw, 0, bw, self.height())

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.sync()
