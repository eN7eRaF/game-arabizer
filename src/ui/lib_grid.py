# @arabizer-part indent=4
# ================= شبكة ألعاب المكتبة: ترسم LibCard من أي نوع =================
class LibDelegate(StoreDelegate):
    """غلاف طولي 2:3، ثم الاسم وخط التقدّم والحالة والمصدر. ما ينتظر أو توقف رمادي، وما يتنزّل يتلوّن غلافه من أسفله."""
    def __init__(self, grid):
        super().__init__(grid)
        self.grey = {}  # نسخة رمادية من أغلفة ما يتنزّل

    def art_rect(self, cell):
        w = cell.width() - self.grid.GAP
        return QtCore.QRect(cell.x() + self.grid.GAP // 2, cell.y() + 2, w, int(w * self.grid.RATIO))

    def fonts(self):
        """(خط الاسم، خط الحالة)"""
        big, out = BIGMODE["on"], []
        for px, wt in ((18 if big else 14, QtGui.QFont.Weight.Medium), (16 if big else 12, QtGui.QFont.Weight.Normal)):
            f = QtGui.QFont(self.grid.font())
            f.setPixelSize(px)
            f.setWeight(wt)
            out.append(f)
        return out

    def text_h(self):
        return sum(QtGui.QFontMetrics(f).height() for f in self.fonts()) + 30

    def btn_geo(self, card, cell, active):
        """(مكان زر الغلاف، نصه، شكله) أو None."""
        b = card.button(active)
        if not b:
            return None
        a = self.art_rect(cell)
        if b[1] == "accent":
            f = QtGui.QFont(self.grid.font())
            f.setWeight(QtGui.QFont.Weight.DemiBold)
            h = 48 if BIGMODE["on"] else 42
            w = min(a.width() - 24, QtGui.QFontMetrics(f).horizontalAdvance(b[0]) + 36)
            return (QtCore.QRect(a.center().x() - w // 2, a.bottom() - h - 11, w, h),) + b
        return (self.btn_rect(cell),) + b

    def play_d(self, a):
        return max(28, min(64, a.height() // 3))

    def paint(self, p, opt, idx):
        g = self.grid
        card = g.card(idx)
        if card is None:
            return
        a, big = self.art_rect(opt.rect), BIGMODE["on"]
        now, on, over = time.time(), g.is_current(idx), g.hover == idx.row()
        z = g.zoom_of(card.key)
        r = QtCore.QRectF(a)
        p.save()
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        self.paint_art(p, card, a, z, now)
        quick = (on or over) and g.quick(card)
        if quick:
            self.paint_play(p, r)
        if z > 0.01 and not on:
            p.setPen(QtGui.QPen(QtGui.QColor(255, 255, 255, int(170 * z)), 1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(0.8, 0.8, -0.8, -0.8), 12, 12)
        if on:
            p.setPen(QtGui.QPen(QtGui.QColor(colors["accent"]), 4 if big else 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            k = 2 if big else 1  # داخل حدود الغلاف: خارجها يُقص عند حافة الصفحة
            p.drawRoundedRect(r.adjusted(k, k, -k, -k), 12, 12)
        nf, sf = self.fonts()
        if card.running():
            self.paint_pill(p, "●  قيد التشغيل", a.x() + 12, a.y() + 12, sf, colors["accent"], colors["on_accent"])
        if card.badge():
            self.paint_pill(p, card.badge(), None, a.y() + 10, sf, colors["okbg"], colors["ok"], a.right() - 9)
        b = self.btn_geo(card, opt.rect, on or over)
        if b:
            self.paint_btn(p, *b)
        self.paint_text(p, card, a, nf, sf)
        p.restore()

    def paint_art(self, p, card, a, z, now):
        """الصورة أو بديلها، وما فوقها أثناء التنزيل."""
        pm, real = self.grid.main.covers.get(card, a.width(), a.height(), self.grid.devicePixelRatioF())
        r = QtCore.QRectF(a)
        waiting = not real and now < card.wait
        soft = pm is None or waiting or z > 0.01 or card.line_h > 2 or self.grid.film_key == card.key
        if not soft:
            p.drawPixmap(a.topLeft(), pm)
            return
        p.save()
        clip = QtGui.QPainterPath()
        clip.addRoundedRect(r, 12, 12)
        p.setClipPath(clip)
        if pm is None or waiting:  # هيكل هادئ حتى تصل الصورة، ويتلألأ ما دامت تُجلب من الإنترنت
            p.fillRect(r, _qc("panel2", "#242527"))
            if waiting:
                w = r.width() * 0.6
                x = r.right() - (r.width() + w) * ((now * 0.7) % 1.0)  # يمرّ من اليمين لليسار
                hi = QtGui.QColor(255, 255, 255, 22 if colors.get("bg", "#000").lower() < "#8" else 90)
                lo = QtGui.QColor(255, 255, 255, 0)
                gr = QtGui.QLinearGradient(x, 0, x + w, 0)
                for at, c in ((0, lo), (0.5, hi), (1, lo)):
                    gr.setColorAt(at, c)
                p.fillRect(r, gr)
                self.grid.animate(card.key)
        else:
            k = 1.0 + 0.06 * z
            full = QtCore.QRectF(pm.rect())
            src = QtCore.QRectF(0, 0, full.width() / k, full.height() / k)
            src.moveCenter(full.center())
            p.drawPixmap(r, pm, src)
            self.paint_frame(p, card, r)
        if card.line_h > 2:
            self.paint_missing(p, card, r, pm)
        p.restore()

    def paint_frame(self, p, card, r):
        """غلاف متحرك (GIF): إطاره الحالي فوق صورته الثابتة، ما دام المؤشر أو التحديد عليه."""
        fr = self.grid.film.currentPixmap() if self.grid.film_key == card.key else None
        if fr is None or fr.isNull():
            return
        k = (fr.width() / fr.height()) / (r.width() / r.height())
        size = QtCore.QSizeF(fr.size()).scaled(r.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding
                                               if min(k, 1 / k) >= 0.86 else Qt.AspectRatioMode.KeepAspectRatio)
        to = QtCore.QRectF(QtCore.QPointF(0, 0), size)
        to.moveCenter(r.center())
        p.drawPixmap(to, fr, QtCore.QRectF(fr.rect()))

    def paint_missing(self, p, card, r, pm):
        """ما لم يُنزَّل بعد رمادي معتم من أعلى الغلاف، وبينه وبين ما نزل خط ذهبي رفيع."""
        _t, _tone, ratio, frozen = card.state()
        ratio = max(0.0, min(1.0, ratio or 0.0))
        top = QtCore.QRectF(r.x(), r.y(), r.width(), r.height() * (1.0 - ratio))
        if top.height() < 1:
            return
        p.setClipRect(top, Qt.ClipOperation.IntersectClip)
        if pm is not None:
            if self.grey.get(card.key, (0,))[0] != pm.cacheKey():
                if len(self.grey) > 20:
                    self.grey.clear()
                self.grey[card.key] = (pm.cacheKey(), QtGui.QPixmap.fromImage(
                    pm.toImage().convertToFormat(QtGui.QImage.Format.Format_Grayscale8)))
            gm = self.grey[card.key][1]
            p.drawPixmap(r, gm, QtCore.QRectF(gm.rect()))
        p.fillRect(r, QtGui.QColor(0, 0, 0, 120))
        if ratio > 0:
            p.fillRect(QtCore.QRectF(r.x(), top.bottom() - 2, r.width(), 2),
                       _qc("wait", "#3A3E47") if frozen else _qc("accent", "#E0BC72"))

    def paint_play(self, p, r):
        """علامة التشغيل السريع وسط الغلاف."""
        clip = QtGui.QPainterPath()
        clip.addRoundedRect(r, 12, 12)
        p.fillPath(clip, QtGui.QColor(0, 0, 0, 55))
        d, c = self.play_d(r), r.center()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QtGui.QColor(0, 0, 0, 150))
        p.drawEllipse(c, d / 2, d / 2)
        p.setBrush(QtGui.QColor("white"))
        p.drawPolygon(QtGui.QPolygonF([QtCore.QPointF(c.x() - d * 0.14, c.y() - d * 0.22),
                                       QtCore.QPointF(c.x() - d * 0.14, c.y() + d * 0.22),
                                       QtCore.QPointF(c.x() + d * 0.24, c.y())]))

    def paint_pill(self, p, text, x, y, font, bg, fg, right=None):
        f = QtGui.QFont(font)
        f.setWeight(QtGui.QFont.Weight.DemiBold)
        fm = QtGui.QFontMetrics(f)
        w, h = fm.horizontalAdvance(text) + 20, fm.height() + 8
        r = QtCore.QRectF(right - w if x is None else x, y, w, h)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QtGui.QColor(bg))
        p.drawRoundedRect(r, 12, 12)
        p.setFont(f)
        p.setPen(QtGui.QColor(fg))
        p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), text)

    def paint_btn(self, p, r, text, kind):
        bg, fg = {"accent": (colors["accent"], colors["on_accent"]), "busy": (colors["panel3"], colors["text"])}.get(
            kind, ("#EBEBEB", "#141414"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QtGui.QColor(bg))
        p.drawRoundedRect(QtCore.QRectF(r), 12, 12)
        f = QtGui.QFont(self.grid.font())
        f.setPixelSize(17 if BIGMODE["on"] else 14)
        f.setWeight(QtGui.QFont.Weight.DemiBold)
        p.setFont(f)
        p.setPen(QtGui.QColor(fg))
        p.drawText(r, int(Qt.AlignmentFlag.AlignCenter),
                   QtGui.QFontMetrics(f).elidedText(text, Qt.TextElideMode.ElideRight, r.width() - 16))

    def paint_line(self, p, card, r, tone_ratio):
        """خط التقدّم الرفيع: يمتلئ من اليمين. ذهبي أثناء التعريب، أخضر عند الاكتمال، رمادي في الانتظار."""
        ratio, grey = tone_ratio
        rad = r.height() / 2
        clip = QtGui.QPainterPath()
        clip.addRoundedRect(r, rad, rad)
        p.fillPath(clip, _qc("track", "#2E3139"))
        col = _qc("wait", "#3A3E47") if grey else _qc("ok", "#8CCB9B") if ratio >= 1.0 and not card.moving else \
            _qc("accent", "#E0BC72")
        if card.moving:
            w = r.width() * 0.28
            x = r.left() + (r.width() + w) * ((time.time() * 0.75) % 1.0) - w
            p.save()
            p.setClipPath(clip)
            p.fillRect(QtCore.QRectF(x, r.top(), w, r.height()), col)
            p.restore()
            self.grid.animate(card.key)
        elif ratio > 0:
            w = r.width() * min(1.0, ratio)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(QtCore.QRectF(r.right() - w, r.top(), w, r.height()), rad, rad)

    def paint_text(self, p, card, a, nf, sf):
        al = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute
        txt, tone, ratio, grey = card.state()
        fm = QtGui.QFontMetrics(nf)
        y = a.bottom() + 12
        p.setFont(nf)
        p.setPen(QtGui.QColor(colors["text"]))
        p.drawText(QtCore.QRect(a.x(), y, a.width(), fm.height()), int(al | Qt.AlignmentFlag.AlignRight),
                   fm.elidedText(card.name, Qt.TextElideMode.ElideRight, a.width()))
        y += fm.height() + 6
        if ratio is not None:
            self.paint_line(p, card, QtCore.QRectF(a.x(), y, a.width(), card.line_h), (ratio, grey))
        y += card.line_h + 6
        fm = QtGui.QFontMetrics(sf)
        p.setFont(sf)
        side = card.side()
        sw = fm.horizontalAdvance(side)
        p.setPen(QtGui.QColor(colors["faint"]))
        p.drawText(QtCore.QRect(a.x(), y, sw + 2, fm.height()), int(al | Qt.AlignmentFlag.AlignLeft), side)
        room = a.width() - (sw + 8 if side else 0)
        p.setPen(QtGui.QColor(colors.get(tone) or colors["muted"]))
        p.drawText(QtCore.QRect(a.right() + 1 - room, y, room, fm.height()), int(al | Qt.AlignmentFlag.AlignRight),
                   fm.elidedText("\u200f" + txt, Qt.TextElideMode.ElideRight, room))  # قد يبدأ بنسبة


class LibGrid(StoreGrid):
    """ألعاب قسم من المكتبة. ضغطة تفتح صفحة اللعبة، والزر الأيمن قائمتها، وعلامة التشغيل تشغّلها، والأسهم وEnter للوحة المفاتيح."""
    GAP, RATIO, MINW = 24, 1.5, 168

    def __init__(self, main):
        super().__init__(main)
        self.cards, self.rows = [], {}
        self.dele = LibDelegate(self)
        self.setItemDelegate(self.dele)
        self.keys = False       # التحديد من لوحة المفاتيح: يُرسم. ومن ضغطة الفأرة لا
        self.hover_t = 0.0
        self.down = None        # اللعبة التي بدأت عليها الضغطة
        self._quick = (None, False)
        self.zoom, self.live = {}, set()
        self.film, self.film_key = None, None  # غلاف متحرك يعمل الآن (QMovie)
        self.anim = QtCore.QTimer(self)
        self.anim.setInterval(16)
        self.anim.timeout.connect(self._tick)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._ask_menu)
        self.currentRowChanged.connect(lambda *_: self._film_sync())

    # ---------------- القياس ----------------
    def area(self):
        return self.main.lib_scroll

    def minw(self):
        return 210 if BIGMODE["on"] else self.MINW  # الشاشة الكبيرة: أغلفة تُرى من بعيد

    def cell_h(self, w):
        return int(w * self.RATIO) + self.dele.text_h() + 28

    # ---------------- الألعاب ----------------
    def card(self, idx):
        i = idx.row() if idx is not None and idx.isValid() else -1
        return self.cards[i] if 0 <= i < len(self.cards) else None

    def fill(self, cards):
        """الألعاب نفسها بالترتيب نفسه: تتبدل بياناتها فقط. وإلا تُملأ من جديد، والتحديد والمؤشر يبقيان على لعبتيهما."""
        same = [c.key for c in cards] == [c.key for c in self.cards]
        sel, over = self.card(self.currentIndex()), self.cards[self.hover] if 0 <= self.hover < len(self.cards) else None
        self.cards, self.rows = list(cards), {c.key: i for i, c in enumerate(cards)}
        self._quick = (None, False)
        for c in cards:
            c.grid = self
        if not same:
            self.setUpdatesEnabled(False)
            self.blockSignals(True)
            self.clear()
            self.addItems([c.name for c in cards])
            self.setCurrentRow(self.rows.get(sel.key, -1) if sel else -1)
            self.blockSignals(False)
            self.hover = self.rows.get(over.key, -1) if over else -1
            self.setUpdatesEnabled(True)
        self.viewport().update()

    def touch(self, key):
        """تغيّر شيء في لعبة واحدة: تُرسم وحدها."""
        i = self.rows.get(key)
        if i is None:
            return
        if self._quick[0] == key:
            self._quick = (None, False)
        self.viewport().update(self.visualRect(self.model().index(i, 0)))

    def is_current(self, idx):
        """التحديد يُرسم مع يد التحكم ولوحة المفاتيح فقط."""
        if idx.row() != self.currentRow():
            return False
        pad = getattr(self.main, "pad", None)
        return (pad is not None and pad.cur is self) or (self.keys and self.hasFocus())

    def quick(self, card):
        """هل تُشغَّل من غلافها؟ يُسأل القرص مرة لكل وقوف عليها لا مع كل رسمة."""
        if self._quick[0] != card.key:
            self._quick = (card.key, card.can_play())
        return self._quick[1]

    # ---------------- الحركة ----------------
    def animate(self, key):
        self.live.add(key)
        if not self.anim.isActive():
            self.anim.start()

    def zoom_of(self, key):
        return self.zoom.get(key, 0.0)

    def _tick(self):
        """خطوة واحدة لكل ما يتحرك على الشاشة (تكبير تحت المؤشر، وهيكل الصورة، وشريط التثبيت)، ثم يقف وحده."""
        live, self.live = self.live, set()
        over = self.card(self.model().index(self.hover, 0)) if self.hover >= 0 else None
        step = self.anim.interval() / DS_MOTION["fast"]
        for k in set(self.zoom) | ({over.key} if over else set()):
            goal, z = (1.0 if over and over.key == k else 0.0), self.zoom.get(k, 0.0)
            if z == goal:
                continue
            z = min(goal, z + step) if goal > z else max(goal, z - step)
            self.zoom[k] = z
            if not z:
                del self.zoom[k]
            live.add(k)
        if not live:
            self.anim.stop()
        for k in live:
            self.touch(k)

    def hideEvent(self, ev):
        super().hideEvent(ev)
        self.anim.stop()
        self._film_sync(None)

    # ---------------- الفأرة ----------------
    def _over(self, pos):
        idx = self.indexAt(pos)
        gap = self.GAP // 2
        return idx if idx.isValid() and self.visualRect(idx).adjusted(gap, 0, -gap, -28).contains(pos) else None

    def mouseMoveEvent(self, ev):
        was = self.hover
        super().mouseMoveEvent(ev)
        if self.hover != was:
            self.hover_t = time.time()
            self._glow()
            self._film_sync()
            self.animate(None)

    def leaveEvent(self, ev):
        super().leaveEvent(ev)
        self._glow()
        self._film_sync()
        self.animate(None)

    def _film_sync(self, card=False):
        """الأغلفة المتحركة تتحرك تحت المؤشر أو التحديد فقط: تشغيلها كلها معاً يثقل الجهاز مع مكتبة كبيرة."""
        if card is False:
            card = self.cards[self.hover] if 0 <= self.hover < len(self.cards) else \
                self.card(self.currentIndex()) if self.is_current(self.currentIndex()) else None
        key = card.key if card else None
        if key == self.film_key:
            return
        if self.film is not None:
            self.film.stop()
            self.film.deleteLater()
        old, self.film, self.film_key = self.film_key, None, None
        path = self.main.covers.path(key)
        if path and _is_animated(path):
            self.film, self.film_key = QtGui.QMovie(path, parent=self), key
            self.film.frameChanged.connect(lambda *_: self.touch(key))
            self.film.start()
        self.touch(old)

    def _glow(self):
        """لون الغلاف تحت المؤشر ينعكس على الصفحة (الخيار «لون الغلاف» في الإعدادات)."""
        if not cfg.get("ambient", False):
            return
        card = self.cards[self.hover] if 0 <= self.hover < len(self.cards) else None
        if card is None:
            QtCore.QTimer.singleShot(250, lambda: self.hover < 0 and self.main.ambient(None))
            return
        a = self.dele.art_rect(self.visualRect(self.model().index(self.hover, 0)))
        pm, real = self.main.covers.get(card, a.width(), a.height(), self.devicePixelRatioF())
        if real:
            self.main.ambient(pm)

    def mousePressEvent(self, ev):
        self.keys = False
        super().mousePressEvent(ev)
        self.down = self.card(self._over(ev.position().toPoint())) if ev.button() == Qt.MouseButton.LeftButton else None

    def mouseReleaseEvent(self, ev):
        super().mouseReleaseEvent(ev)
        pos = ev.position().toPoint()
        idx = self._over(pos)
        card, down, self.down = self.card(idx), self.down, None
        if card is None or down is None or down.key != card.key or ev.button() != Qt.MouseButton.LeftButton:
            return
        cell = self.visualRect(idx)
        b, a = self.dele.btn_geo(card, cell, True), self.dele.art_rect(cell)
        c, d = a.center(), self.dele.play_d(a) / 2 + 6
        if b and b[0].contains(pos):
            go = card.press
        # التشغيل السريع فقط بعد ظهور علامته بوضوح (لا ضغطة عابرة تمر على منتصف الغلاف فتشغّل اللعبة)
        elif self.hover == idx.row() and time.time() - self.hover_t >= 0.45 and self.quick(card) and \
                (pos.x() - c.x()) ** 2 + (pos.y() - c.y()) ** 2 <= d * d:
            go = card.play
        else:
            go = card.open
        QtCore.QTimer.singleShot(0, go)  # بعد انتهاء الحدث: فتح الصفحة قد يعيد بناء المكتبة

    def _ask_menu(self, pos):
        idx = self.indexAt(pos)
        if self.keys and self.currentIndex().isValid():  # زر القائمة في لوحة المفاتيح
            idx = self.currentIndex()
            pos = self.visualRect(idx).center()
        self.menu(pos, idx)

    def menu(self, pos, idx=None):
        card = self.card(self.indexAt(pos) if idx is None else idx)
        m = card and card.menu()
        if m:
            m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            m.popup(self.viewport().mapToGlobal(pos))

    def viewportEvent(self, ev):
        if ev.type() == QtCore.QEvent.Type.ToolTip:
            card = self.card(self._over(ev.pos()))
            QtWidgets.QToolTip.showText(ev.globalPos(), card.tip() if card else "", self)
            return True
        return super().viewportEvent(ev)

    # ---------------- لوحة المفاتيح ----------------
    def focusInEvent(self, ev):
        super().focusInEvent(ev)
        if ev.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason) and self.count():
            self.keys = True
            self.setCurrentRow(max(0, self.currentRow()))
            self.scrollTo(self.currentIndex())
            self.viewport().update()

    def focusOutEvent(self, ev):
        super().focusOutEvent(ev)
        self.viewport().update()

    def keyPressEvent(self, ev):
        card = self.card(self.currentIndex())
        if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and card:  # لا itemActivated: على الماك ضغطتان لا ضغطة
            QtCore.QTimer.singleShot(0, card.open)
            return
        self.keys = True
        super().keyPressEvent(ev)
        self.scrollTo(self.currentIndex())
        self.viewport().update()

    def scrollTo(self, idx, hint=QtWidgets.QAbstractItemView.ScrollHint.EnsureVisible):
        pad = getattr(self.main, "pad", None)
        if pad is not None and idx.isValid() and (pad.cur is self or self.keys and self.hasFocus()):
            pad._follow(self.area(), self, self.visualRect(idx))


class LibSection(QtWidgets.QWidget):
    """قسم في المكتبة: عنوان وعدد (مع التجميع)، وتحتهما شبكته. يبقى مع كل تحديث وتتبدل ألعابه."""
    def __init__(self, main):
        super().__init__()
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(18)
        self.head = QtWidgets.QWidget()
        h = QtWidgets.QHBoxLayout(self.head)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(10)
        self.title, self.count_ = label("", "secTitle"), label("", "secCount")
        h.addWidget(self.title)
        h.addWidget(self.count_, 0, Qt.AlignmentFlag.AlignVCenter)
        h.addStretch(1)
        v.addWidget(self.head)
        self.grid = LibGrid(main)
        self.host = StoreGridHost(self.grid)
        v.addWidget(self.host)

    def fill(self, title, cards):
        self.head.setVisible(bool(title))
        self.title.setText(title)
        self.count_.setText(str(len(cards)))
        self.grid.fill(cards)
        self.host.fit()
