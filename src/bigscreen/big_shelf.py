# @arabizer-part indent=4
# ================= مكتبة الشاشة الكبيرة («السهل الممتنع»): صورة اللعبة تملأ الشاشة، وصف أغلفة تحتها =================
class PadHints(QtWidgets.QWidget):
    """تلميحات أزرار يد التحكم أسفل الشاشة: حرف في دائرة، وما يفعله بجانبه."""
    def __init__(self):
        super().__init__()
        self.items = []

    def set_items(self, items):
        self.items = items
        self.setFixedHeight(56 if BIGMODE["on"] else 40)
        self.setAccessibleName("، ".join("%s %s" % x for x in items))
        self.update()

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        big = BIGMODE["on"]
        f, fk = QtGui.QFont(self.font()), QtGui.QFont(self.font())
        f.setPixelSize(16 if big else 13)
        fk.setPixelSize(13 if big else 11)
        fk.setWeight(QtGui.QFont.Weight.DemiBold)
        d, gap = (30, 32) if big else (22, 20)
        x, cy = self.width() - (72 if big and self.width() >= 1200 else 48), self.height() / 2
        for k, t in self.items:
            kw = max(d, QtGui.QFontMetrics(fk).horizontalAdvance(k) + 16)
            tw = QtGui.QFontMetrics(f).horizontalAdvance(t)
            if x - kw - 8 - tw < 16:
                break
            r = QtCore.QRectF(x - kw, cy - d / 2, kw, d)
            p.setPen(QtGui.QPen(_qc("faint", "#727272"), 1.5))
            p.drawRoundedRect(r, d / 2, d / 2)
            p.setPen(_qc("text", "#EBEBEB"))
            p.setFont(fk)
            p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), k)
            p.setFont(f)
            p.drawText(QtCore.QRectF(x - kw - 8 - tw, 0, tw + 1, self.height()), int(Qt.AlignmentFlag.AlignCenter), t)
            x -= kw + 8 + tw + gap
        p.end()


class BigCover(Tile):
    """غلاف في صف الشاشة الكبيرة. من نوع Tile ليعرفه التنقل بيد التحكم (اللعبة، قائمتها، فتحها)."""
    def __init__(self, shelf, it, i):  # noqa — لا نبني بطاقة المكتبة كاملة: الغلاف وحده
        QtWidgets.QFrame.__init__(self, shelf)
        self.main, self.it, self.path, self.shelf, self.i = shelf.main, it, it.get("path", ""), shelf, i
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(it.get("name", ""))
        self.pm, self._key = None, None

    def sizeHint(self):
        return QtCore.QSize(190, 285)

    def enterEvent(self, e):
        if e is None:  # يد التحكم وقفت عليه (الفأرة تمر فوقه بلا اختيار)
            self.shelf.select(self.i)

    def leaveEvent(self, e):
        pass

    def resizeEvent(self, e):
        pass

    def sync_state(self):
        pass

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            if self.shelf.cur == self.i:
                self.main.open_game(self.path)
            else:
                self.shelf.select(self.i)

    def mouseReleaseEvent(self, e):
        pass

    def contextMenuEvent(self, e):
        self.main.build_game_menu(self.path, self.it).popup(e.globalPos())

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        r = QtCore.QRectF(self.rect()).adjusted(8, 8, -8, -8)  # مكان الإطار حول الغلاف المختار
        if self.pm is None:  # مرة واحدة بالمقاس الأكبر: التكبير والتصغير مع الحركة لا يعيد القراءة
            c = find_cover(self.it, allow_net=False) or find_wide(self.it, allow_net=False)
            self.pm = make_cover(c, 260, 390, self.it.get("name", ""), "")
        t = self.shelf.weight(self.i)
        clip = QtGui.QPainterPath()
        clip.addRoundedRect(r, 16, 16)
        p.save()
        p.setClipPath(clip)
        p.fillRect(r, _qc("bg", "#141414"))
        p.setOpacity(0.7 + 0.3 * t)
        p.drawPixmap(r, self.pm, QtCore.QRectF(self.pm.rect()))
        p.restore()
        if t > 0.5:
            p.setPen(QtGui.QPen(_qc("text", "#EBEBEB"), 3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QtCore.QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5), 21, 21)
        p.end()


class BigShelf(QtWidgets.QWidget):
    """صفحة المكتبة في الشاشة الكبيرة: اسم اللعبة المختارة وخط تعريبها، وصف الأغلفة، والمختار أكبر بإطار أبيض."""
    GAP = 6  # مع هامش 8 حول كل غلاف = 22 بين الغلافين

    def __init__(self, main):
        super().__init__()
        self.main, self.items, self.covers, self.cur, self.pos = main, [], [], 0, 0.0
        self.hero = None  # (المسار، المقاس، الصورة)
        self.sig = None
        self.hero_old, self.hero_t = None, 1.0  # صورة اللعبة السابقة تذوب في الجديدة
        self.hero_an = QtCore.QVariantAnimation(self)
        self.hero_an.setDuration(DS_MOTION["dialog"])
        self.hero_an.setStartValue(0.0)
        self.hero_an.setEndValue(1.0)
        self.hero_an.valueChanged.connect(self._hero_step)
        self.an = QtCore.QVariantAnimation(self)
        self.an.setDuration(DS_MOTION["base"])
        self.an.setEasingCurve(QtCore.QEasingCurve.Type.OutQuart)
        self.an.valueChanged.connect(self._slide)
        top = QtWidgets.QHBoxLayout(self)
        top.setContentsMargins(72, 10, 72, 0)
        top.setSpacing(6)
        self.tabs = {}
        for k, t in (("all", "كل الألعاب"), ("done", "المعرّبة"), ("wait", "بانتظار التعريب")):
            b = QtWidgets.QPushButton(t)
            b.setObjectName("bigFilter")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda *_, k=k: main.lib_filter_set(k))
            top.addWidget(b, 0, Qt.AlignmentFlag.AlignTop)
            self.tabs[k] = b
        top.addStretch(1)
        g = QtWidgets.QPushButton("شبكة وإضافة ألعاب")
        g.setObjectName("bigFilter")
        g.setToolTip("كل الألعاب في شبكة، مع البحث والإضافة والترتيب")
        g.setCursor(Qt.CursorShape.PointingHandCursor)
        g.clicked.connect(lambda *_: main.big_grid_set(True))
        top.addWidget(g, 0, Qt.AlignmentFlag.AlignTop)
        self.tm = QtCore.QTimer(self)  # «يُعرّب الآن 64٪» يتقدم وأنت تنظر
        self.tm.setInterval(1000)
        self.tm.timeout.connect(lambda: self.isVisible() and getattr(main, "busy", False) and self.update())
        self.tm.start()

    def item(self):
        return self.items[self.cur] if 0 <= self.cur < len(self.items) else None

    def set_items(self, items):
        for k, b in self.tabs.items():
            b.setChecked(k == self.main.lib_filter)
        sig = [(x.get("path"), x.get("name"), x.get("cover")) for x in items]
        old = self.item()
        self.items = items
        if sig == self.sig:
            for c, it in zip(self.covers, items):
                c.it = it
            self.update()
            return
        self.sig = sig
        for c in self.covers:
            c.hide()
            c.deleteLater()
        self.covers = [BigCover(self, it, i) for i, it in enumerate(items)]
        i = next((i for i, x in enumerate(items) if old and x.get("path") == old.get("path")), 0)
        self.cur, self.pos = i, float(i)
        self.place()
        self.update_all()

    def weight(self, i):
        return max(0.0, 1.0 - abs(i - self.pos))

    def select(self, i):
        i = max(0, min(i, len(self.items) - 1))
        if i == self.cur or not self.items:
            return
        self.cur = i
        self.an.stop()
        self.an.setStartValue(float(self.pos))
        self.an.setEndValue(float(i))
        self.an.start()
        self.update_all()
        pad = getattr(self.main, "pad", None)
        if pad is not None:
            pad.hints()

    def _slide(self, v):
        self.pos = float(v)
        self.place()

    def _hero_step(self, v):
        self.hero_t = float(v)
        if self.hero_t >= 1.0:
            self.hero_old = None
        self.update_all()

    def scale(self):
        return max(0.55, min(1.0, (self.height() - 40) / 680.0))

    def place(self):
        """الغلاف المختار عند بداية السطر (يميناً)، والتالية بعده. ما خرج من الشاشة يُخفى."""
        k, w = self.scale(), self.width()
        m = 72 if w >= 1200 else 40
        base = self.height() - 8
        ws = [int((190 + 70 * self.weight(i)) * k) for i in range(len(self.covers))]
        n = int(self.pos)
        off = sum(x + 16 + self.GAP for x in ws[:n]) + (self.pos - n) * ((ws[n] + 16 + self.GAP) if n < len(ws) else 0)
        right = w - m + 8 + off
        for c, cw in zip(self.covers, ws):
            on = right > 0 and right - cw - 16 < w
            if on:
                h = int(cw * 1.5)
                c.setGeometry(int(right - cw - 16), base - h - 16, cw + 16, h + 16)
                c.update()
            if c.isHidden() == on:
                c.setVisible(on)
            right -= cw + 16 + self.GAP

    def resizeEvent(self, e):
        super().resizeEvent(e)
        m = 60 if self.width() >= 1200 else 28
        self.layout().setContentsMargins(m, 10, m, 0)
        self.place()

    def update_all(self):
        self.update()
        self.main.big_col.update()

    def paint_bg(self, p, rect):
        """خلفية الشاشة كلها (تحت الشريط العلوي أيضاً): صورة اللعبة المختارة يغمرها السواد نحو الأسفل."""
        it, bg = self.item(), _qc("bg", "#141414")
        if it is None:
            return
        key = (it.get("path"), rect.width(), rect.height())
        if self.hero is None or self.hero[0] != key:
            f = find_hero(it, allow_net=False) or find_wide(it, allow_net=False) or find_cover(it, allow_net=False)
            pm = QtGui.QPixmap(f) if f else QtGui.QPixmap()
            if not pm.isNull():
                pm = pm.scaled(rect.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                               Qt.TransformationMode.SmoothTransformation)
                pm = pm.copy((pm.width() - rect.width()) // 2, 0, rect.width(), rect.height())
            if self.hero is not None and self.hero[0][1:] == key[1:] and self.isVisible():
                self.hero_old, self.hero_t = self.hero[1], 0.0
                QtCore.QTimer.singleShot(0, self.hero_an.start)
            self.hero = (key, pm)
        if self.hero_old is not None and not self.hero_old.isNull():
            p.drawPixmap(rect.topLeft(), self.hero_old)
        if not self.hero[1].isNull():
            p.setOpacity(self.hero_t)
            p.drawPixmap(rect.topLeft(), self.hero[1])
            p.setOpacity(1.0)
        elif self.hero_old is not None:
            p.setOpacity(self.hero_t)
            p.fillRect(rect, bg)
            p.setOpacity(1.0)
        g = QtGui.QLinearGradient(0, rect.bottom(), 0, rect.top())
        for at, a in ((0.0, 255), (0.38, 255), (0.70, 140), (1.0, 191)):
            c = QtGui.QColor(bg)
            c.setAlpha(a)
            g.setColorAt(at, c)
        p.fillRect(rect, g)

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        it, k, w = self.item(), self.scale(), self.width()
        m = 72 if w >= 1200 else 40
        al = int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute)
        f = QtGui.QFont(self.font())
        if it is None:
            f.setPixelSize(22)
            p.setFont(f)
            p.setPen(_qc("muted", "#A6A6A6"))
            p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter), "لا ألعاب هنا.")
            return
        cover_top = self.height() - 8 - int(260 * k * 1.5) - 16
        y = cover_top - int(40 * k)
        txt, tone, ratio, grey = tile_state(self.main, it)
        if tone == "ok":
            txt = "معرّبة"
        f.setPixelSize(max(15, int(18 * k)))
        p.setFont(f)
        lw = min(400, w // 3)
        tcol = _qc(tone, "#E0BC72")
        track = QtCore.QRectF(w - m - lw, y, lw, 3)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QtGui.QColor(255, 255, 255, 40))
        p.drawRoundedRect(track, 1.5, 1.5)
        p.setBrush(_qc("wait", "#3A3E47") if grey else tcol)
        fw = lw * max(0.0, min(1.0, ratio))
        p.drawRoundedRect(QtCore.QRectF(track.right() - fw, y, fw, 3), 1.5, 1.5)
        p.setPen(tcol)
        p.drawText(QtCore.QRectF(m, y - 16, w - 2 * m - lw - 16, 34), al, txt)
        f.setWeight(QtGui.QFont.Weight.Light)
        name = it.get("_display") or it.get("name", "")
        size = int(72 * k)
        while size > 34:  # الاسم الطويل يصغر حتى يتسع في سطر، ثم يُختصر
            f.setPixelSize(size)
            if QtGui.QFontMetrics(f).horizontalAdvance(name) <= w - 2 * m:
                break
            size -= 4
        p.setFont(f)
        p.setPen(_qc("text", "#EBEBEB"))
        fm = QtGui.QFontMetrics(f)
        p.drawText(QtCore.QRectF(m, y - 20 - fm.height(), w - 2 * m, fm.height()), al,
                   fm.elidedText(name, Qt.TextElideMode.ElideRight, w - 2 * m))
        p.end()


class BigCol(QtWidgets.QWidget):
    """عمود الصفحات والشريط العلوي: في مكتبة الشاشة الكبيرة تُرسم صورة اللعبة خلفهما معاً."""
    shelf = None

    def paintEvent(self, e):
        if self.shelf is not None and self.shelf.isVisible():
            p = QtGui.QPainter(self)
            self.shelf.paint_bg(p, self.rect())
            p.end()
