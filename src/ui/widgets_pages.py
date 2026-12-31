# @arabizer-part indent=4
class Onboarding(QtWidgets.QWidget):
    """ترحيب أول مرة: ثلاث شاشات قصيرة بنقاط تقدم وانتقال ناعم، فوق البرنامج بخلفية معتمة."""
    STEPS = [("ع", "أهلاً في معرّب الألعاب",
              "يعرّب ألعابك بضغطة: يترجم النصوص ويضبط الخط العربي واتجاه الكتابة، ويحفظ كل شيء لتعيده متى شئت."),
             ("+", "أضف ألعابك",
              "اسحب مجلد اللعبة إلى النافذة، أو اضغط «إضافة لعبة»، أو ادخل بحسابك في Steam أو F95zone أو itch.io فتظهر ألعابك تلقائياً."),
             ("▶", "عرّب والعب",
              "من صفحة اللعبة اضغط «تعريب» ثم «العب». النصوص التي تظهر أثناء اللعب ولم تُترجم تُعرّب مباشرة.")]

    def __init__(self, host, done):
        super().__init__(host)
        self.done_cb, self.i = done, 0
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("onbShade")
        self.setGeometry(host.rect())
        lay = QtWidgets.QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.card = QtWidgets.QFrame()
        self.card.setObjectName("onbCard")
        self.card.setFixedWidth(460)
        lay.addWidget(self.card, 0, Qt.AlignmentFlag.AlignCenter)
        v = QtWidgets.QVBoxLayout(self.card)
        v.setContentsMargins(34, 34, 34, 26)
        v.setSpacing(14)
        self.icon = QtWidgets.QLabel()
        self.icon.setObjectName("onbIcon")
        self.icon.setFixedSize(72, 72)
        self.icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignHCenter)
        self.title = TextLabel()
        self.title.setObjectName("onbTitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(self.title)
        self.body = TextLabel()
        self.body.setObjectName("onbBody")
        self.body.setWordWrap(True)
        self.body.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.body.setMinimumHeight(64)
        v.addWidget(self.body)
        dots = QtWidgets.QHBoxLayout()
        dots.setSpacing(6)
        dots.addStretch(1)
        self.dots = []
        for _ in self.STEPS:
            d = QtWidgets.QFrame()
            d.setObjectName("onbDot")
            d.setFixedHeight(6)
            dots.addWidget(d)
            self.dots.append(d)
        dots.addStretch(1)
        v.addLayout(dots)
        row = QtWidgets.QHBoxLayout()
        self.skip = QtWidgets.QPushButton("تخطّي")
        self.skip.setObjectName("toastBtn")
        self.skip.setCursor(Qt.CursorShape.PointingHandCursor)
        self.skip.clicked.connect(self.finish)
        self.nxt = QtWidgets.QPushButton("التالي")
        self.nxt.setObjectName("onbNext")
        self.nxt.setCursor(Qt.CursorShape.PointingHandCursor)
        self.nxt.clicked.connect(self.next)
        row.addWidget(self.nxt)
        row.addStretch(1)
        row.addWidget(self.skip)
        v.addLayout(row)
        self.cfx = QtWidgets.QGraphicsOpacityEffect(self.card)
        self.card.setGraphicsEffect(self.cfx)
        self.show_step(0)
        self.show()
        self.raise_()

    def show_step(self, i):
        self.i = i
        ic, t, b = self.STEPS[i]
        self.icon.setText(ic)
        self.title.setText(t)
        self.body.setText(b)
        self.nxt.setText("ابدأ" if i == len(self.STEPS) - 1 else "التالي")
        for k, d in enumerate(self.dots):
            d.setFixedWidth(22 if k == i else 6)
            d.setProperty("on", "true" if k == i else "false")
            repolish(d)
        an = QtCore.QPropertyAnimation(self.cfx, b"opacity", self)
        an.setDuration(DS_MOTION["dialog"])
        an.setStartValue(0.0)
        an.setEndValue(1.0)
        an.setEasingCurve(QtCore.QEasingCurve.Type.OutQuart)
        an.start(QtCore.QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

    def next(self):
        if self.i < len(self.STEPS) - 1:
            self.show_step(self.i + 1)
        else:
            self.finish()

    def finish(self):
        fx = QtWidgets.QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(fx)
        an = QtCore.QPropertyAnimation(fx, b"opacity", self)
        an.setDuration(DS_MOTION["base"])
        an.setStartValue(1.0)
        an.setEndValue(0.0)
        an.finished.connect(lambda: (self.hide(), self.deleteLater(), self.done_cb()))
        an.start(QtCore.QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

    def resizeEvent(self, e):
        super().resizeEvent(e)


class WideArt(QtWidgets.QFrame):
    """صورة عريضة بحواف دائرية تملأ مساحتها (بطاقات المكتبة ومعرض صفحة اللعبة)."""
    def __init__(self, radius=18):
        super().__init__()
        self.radius = radius
        self.pm = None
        self.name = ""
        self.hue = 220
        self.hover = False
        self.ring = False
        self.dim = 0
        self.play_mark = False
        self._cache = None
        self.zoom = 0.0  # حركة التمرير مثل GameHub: تكبير ناعم للصورة وإطار فاتح
        self._zanim = None
        self.skeleton_until = 0.0  # هيكل متلألئ أثناء انتظار الصورة
        self._fade = 1.0
        self._skt = None

    def start_skeleton(self, secs=6.0):
        self.skeleton_until = time.time() + secs
        if self._skt is None:
            self._skt = QtCore.QTimer(self)
            self._skt.setInterval(33)
            self._skt.timeout.connect(self._sk_tick)
        self._skt.start()

    def _sk_tick(self):
        try:
            if self.pm is not None or time.time() > self.skeleton_until:
                self._skt.stop()
            if self.isVisible():
                self.update()
        except RuntimeError:
            pass

    def _fade_in(self):
        an = QtCore.QVariantAnimation(self)
        an.setStartValue(0.0)
        an.setEndValue(1.0)
        an.setDuration(DS_MOTION["dialog"])
        an.setEasingCurve(QtCore.QEasingCurve.Type.OutQuart)

        def st(v):
            try:
                self._fade = float(v)
                self.update()
            except RuntimeError:
                pass
        an.valueChanged.connect(st)
        an.start(QtCore.QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

    def animate_hover(self, on):
        if self._zanim is None:
            self._zanim = QtCore.QVariantAnimation(self)
            self._zanim.setEasingCurve(QtCore.QEasingCurve.Type.OutQuart)
            self._zanim.valueChanged.connect(self._zstep)
        self._zanim.stop()
        self._zanim.setDuration(DS_MOTION["fast"])
        self._zanim.setStartValue(float(self.zoom))
        self._zanim.setEndValue(1.0 if on else 0.0)
        self._zanim.start()

    def _zstep(self, v):
        try:
            self.zoom = float(v)
            self.update()
        except RuntimeError:
            pass

    def set_image(self, path, name=None):
        import hashlib
        if name is not None:
            self.name = name or ""
        self.hue = int(hashlib.md5((self.name or "?").encode("utf-8")).hexdigest()[:4], 16) % 360
        if getattr(self, "movie", None) is not None:
            self.movie.stop()
            self.movie.deleteLater()
            self.movie = None
        if path and _is_animated(path):  # صورة متحركة (GIF / WebP متحرك): نعرض إطاراتها
            mv = QtGui.QMovie(path)
            mv.setParent(self)  # تُحذف الحركة مع الصورة فلا تحدّث عنصراً محذوفاً
            mv.setCacheMode(QtGui.QMovie.CacheMode.CacheAll)
            mv.frameChanged.connect(self._movie_frame)
            self.movie = mv
            mv.start()
            if not self.isVisible():
                mv.setPaused(True)
            pm = mv.currentPixmap()
        else:
            pm = QtGui.QPixmap(path) if path else QtGui.QPixmap()
        had = self.pm is not None
        self.pm = None if pm.isNull() else pm
        self._cache = None
        if self.pm is not None and not had and self.isVisible():
            self._fade = 0.0
            self._fade_in()  # ظهور تدريجي للصورة بدل القفزة
        self.update()

    def _paint_contained(self, p, r):
        """المعرض: الصورة كاملة بلا قص، وما يبقى من الإطار يملؤه ضباب ألوانها."""
        mode = Qt.TransformationMode.FastTransformation if getattr(self, "fast", False) \
            else Qt.TransformationMode.SmoothTransformation
        key = (self.width(), self.height(), "contain")
        if not self._cache or self._cache[0] != key:
            s = self.pm.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio, mode)
            glow = None
            if (self.width() - s.width()) + (self.height() - s.height()) > 6:
                glow = self.pm.scaled(24, 14, Qt.AspectRatioMode.IgnoreAspectRatio,
                                      Qt.TransformationMode.SmoothTransformation)
            self._cache = (key, s, glow)
        s, glow = self._cache[1], self._cache[2]
        p.fillRect(r, QtGui.QColor(colors.get("panel", "#1C1D1F")))
        p.setOpacity(self._fade)
        if glow is not None:
            p.setOpacity(self._fade * 0.45)
            p.drawPixmap(r, glow, QtCore.QRectF(glow.rect()))
            p.setOpacity(self._fade)
        p.drawPixmap(int((self.width() - s.width()) / 2), int((self.height() - s.height()) / 2), s)
        p.setOpacity(1.0)

    def _movie_frame(self, *_):
        try:
            mv = getattr(self, "movie", None)
            if mv is None:
                return
            pm = mv.currentPixmap()
            if not pm.isNull():
                self.pm = pm
                self._cache = None
                self.update()
        except RuntimeError:  # حُذفت الصورة وما زالت الحركة تعمل
            try:
                self.sender() and self.sender().stop()
            except Exception:  # noqa
                pass

    def showEvent(self, ev):
        if getattr(self, "movie", None) is not None:
            self.movie.setPaused(False)
        super().showEvent(ev)

    def hideEvent(self, ev):
        if getattr(self, "movie", None) is not None:
            self.movie.setPaused(True)  # لا نستهلك المعالج لصورة غير ظاهرة
        super().hideEvent(ev)

    def paintEvent(self, ev):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        # بطاقات المكتبة: الإطار كله (لا الصورة وحدها) يكبر عند التمرير/التحديد مثل GameHub
        gp = float(getattr(self, "grow_pad", 0) or 0)
        ins = gp * (1.0 - self.zoom)
        r = QtCore.QRectF(self.rect()).adjusted(ins, ins, -ins, -ins)
        if self.ring:  # المصغّرة المختارة: إطار أبيض تفصله مسافة عن الصورة
            p.setPen(QtGui.QPen(_qc("text", "#EBEBEB"), 2))
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), self.radius + 1, self.radius + 1)
            r = r.adjusted(5, 5, -5, -5)
        if gp and self.zoom > 0.01:  # ظل خفيف تحت البطاقة المرفوعة
            p.setPen(Qt.PenStyle.NoPen)
            for k in range(3):
                p.setBrush(QtGui.QColor(0, 0, 0, int(28 * self.zoom)))
                p.drawRoundedRect(r.adjusted(-k - 1, -k + 1, k + 1, k + 3), self.radius + k, self.radius + k)
        clip = QtGui.QPainterPath()
        rr = r.adjusted(0, 0, self.radius, 0) if getattr(self, "flat_side", None) == "right" else r
        clip.addRoundedRect(rr, self.radius, self.radius)
        p.setClipPath(clip)
        if self.pm is not None and getattr(self, "contain", False) and \
                self.pm.width() * self.height() < self.pm.height() * self.width() * 1.05:  # الأعرض من الإطار تملؤه
            self._paint_contained(p, r)
        elif self.pm is not None:
            key = (self.width(), self.height())
            if not self._cache or self._cache[0] != key:
                mode = Qt.TransformationMode.FastTransformation if getattr(self, "fast", False) \
                    else Qt.TransformationMode.SmoothTransformation
                self._cache = (key, self.pm.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding, mode))
            s = self._cache[1]
            src = QtCore.QRectF((s.width() - self.width()) / 2, (s.height() - self.height()) / 2,
                                self.width(), self.height())
            if not gp and self.zoom > 0.01:  # المعرض: تكبير الصورة داخل إطار ثابت
                z = 1.0 + 0.06 * self.zoom
                cw, ch = src.width() / z, src.height() / z
                src = QtCore.QRectF(src.center().x() - cw / 2, src.center().y() - ch / 2, cw, ch)
            if self._fade < 0.999:
                p.fillRect(r, QtGui.QColor(colors.get("panel2", "#242527")))
                p.setOpacity(self._fade)
            p.drawPixmap(r, s, src)
            p.setOpacity(1.0)
        elif time.time() < self.skeleton_until:  # هيكل متلألئ حتى تصل الصورة
            base = QtGui.QColor(colors.get("panel2", "#242527"))
            p.fillRect(r, base)
            t = (time.time() * 0.7) % 1.0
            w = r.width() * 0.6
            x = r.right() - (r.width() + w) * t  # يمرّ من اليمين لليسار (اتجاه العربية)
            g = QtGui.QLinearGradient(x, 0, x + w, 0)
            hi = QtGui.QColor(255, 255, 255, 22 if colors.get("bg", "#000").lower() < "#8" else 90)
            c0 = QtGui.QColor(hi)
            c0.setAlpha(0)
            g.setColorAt(0, c0)
            g.setColorAt(0.5, hi)
            g.setColorAt(1, c0)
            p.fillRect(r, g)
        else:
            g = QtGui.QLinearGradient(0, 0, self.width(), self.height())
            g.setColorAt(0, QtGui.QColor.fromHsv(self.hue, 120, 150))
            g.setColorAt(1, QtGui.QColor.fromHsv((self.hue + 40) % 360, 170, 55))
            p.fillRect(r, g)
            p.setPen(QtGui.QColor("white"))
            f = p.font()
            f.setPixelSize(max(13, min(28, self.height() // 7, self.width() // 9)))
            f.setWeight(QtGui.QFont.Weight.DemiBold)
            p.setFont(f)
            p.drawText(r.adjusted(16, 10, -16, -10),
                       int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap), self.name)
        if getattr(self, "shade", False):  # تظليل يبرز النص فوق الصورة (لافتة الصفحة الرئيسية)
            g1 = QtGui.QLinearGradient(self.width(), 0, 0, 0)
            g1.setColorAt(0, QtGui.QColor(0, 0, 0, 215))
            g1.setColorAt(0.55, QtGui.QColor(0, 0, 0, 90))
            g1.setColorAt(1, QtGui.QColor(0, 0, 0, 0))
            p.fillRect(r, g1)
            g2 = QtGui.QLinearGradient(0, self.height(), 0, self.height() * 0.4)
            g2.setColorAt(0, QtGui.QColor(0, 0, 0, 170))
            g2.setColorAt(1, QtGui.QColor(0, 0, 0, 0))
            p.fillRect(r, g2)
        if self.dim:
            p.fillRect(r, QtGui.QColor(0, 0, 0, self.dim))
        if self.play_mark:
            d = max(28, min(64, self.height() // 3))
            c = QtCore.QPointF(self.width() / 2, self.height() / 2)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QtGui.QColor(0, 0, 0, 150))
            p.drawEllipse(c, d / 2, d / 2)
            p.setBrush(QtGui.QColor("white"))
            tri = QtGui.QPolygonF([QtCore.QPointF(c.x() - d * 0.14, c.y() - d * 0.22),
                                   QtCore.QPointF(c.x() - d * 0.14, c.y() + d * 0.22),
                                   QtCore.QPointF(c.x() + d * 0.24, c.y())])
            p.drawPolygon(tri)
        prog = getattr(self, "progress", None)
        if prog is not None:  # شريط تقدم الفيديو أسفل الإطار
            p.fillRect(QtCore.QRectF(0, self.height() - 4, self.width(), 4), QtGui.QColor(255, 255, 255, 50))
            p.fillRect(QtCore.QRectF(0, self.height() - 4, self.width() * max(0.0, min(1.0, prog)), 4),
                       QtGui.QColor(colors.get("accent", "#E0BC72")))
        p.setClipping(False)
        if self.zoom > 0.01 or self.hover:
            a = int(170 * (self.zoom if self.zoom > 0.01 else 1.0))
            pen = QtGui.QPen(QtGui.QColor(255, 255, 255, a))
            pen.setWidthF(1.6)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(0.8, 0.8, -0.8, -0.8), self.radius, self.radius)
        p.end()

class FlowLayout(QtWidgets.QLayout):
    """صف من «الرقائق» يلتف لسطر جديد عند امتلاء العرض."""
    def __init__(self, parent=None, gap=10):
        super().__init__(parent)
        self.items, self.gap = [], gap
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self.items.append(item)

    def count(self):
        return len(self.items)

    def itemAt(self, i):
        return self.items[i] if 0 <= i < len(self.items) else None

    def takeAt(self, i):
        return self.items.pop(i) if 0 <= i < len(self.items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._do(QtCore.QRect(0, 0, w, 0), True)

    def setGeometry(self, r):
        super().setGeometry(r)
        self._do(r, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        sz = QtCore.QSize()
        for it in self.items:
            sz = sz.expandedTo(it.minimumSize())
        return sz

    def _do(self, r, test):
        rtl = QtWidgets.QApplication.layoutDirection() == Qt.LayoutDirection.RightToLeft
        x, y, lh = 0, r.y(), 0
        for it in self.items:
            hs = it.sizeHint()
            if x and x + hs.width() > r.width():
                x, y, lh = 0, y + lh + self.gap, 0
            if not test:
                gx = r.right() - x - hs.width() + 1 if rtl else r.x() + x
                it.setGeometry(QtCore.QRect(QtCore.QPoint(gx, y), hs))
            x += hs.width() + self.gap
            lh = max(lh, hs.height())
        return y + lh - r.y()

class SearchOverlay(QtWidgets.QWidget):
    """بحث سريع بأسلوب GameHub: نافذة في الوسط والخلفية مغبّشة، فيها سجل البحث وألعاب مقترحة ونتائج فورية."""
    def __init__(self, main):
        super().__init__(main.centralWidget())
        self.main = main
        self.hide()
        self.panel = QtWidgets.QFrame(self)
        self.panel.setObjectName("spotPanel")
        pv = QtWidgets.QVBoxLayout(self.panel)
        pv.setContentsMargins(0, 0, 0, 14)
        pv.setSpacing(0)
        top = QtWidgets.QHBoxLayout()
        top.setContentsMargins(22, 14, 22, 14)
        ic = QtWidgets.QLabel()
        ic.setPixmap(make_icon("search", colors["muted"], 24).pixmap(24, 24))
        top.addWidget(ic)
        self.ed = QtWidgets.QLineEdit()
        self.ed.setObjectName("spotEdit")
        self.ed.setPlaceholderText("ابحث في ألعابك…")
        self.ed.textChanged.connect(self.update_results)
        self.ed.returnPressed.connect(self.open_first)
        self.ed.installEventFilter(self)
        top.addWidget(self.ed, 1)
        pv.addLayout(top)
        ln = QtWidgets.QFrame()
        ln.setObjectName("sideHdrLine")
        ln.setFixedHeight(1)
        pv.addWidget(ln)
        self.body = QtWidgets.QWidget()
        self.bv = QtWidgets.QVBoxLayout(self.body)
        self.bv.setContentsMargins(22, 16, 22, 4)
        self.bv.setSpacing(12)
        pv.addWidget(self.body)
        self.results = []
        self.sel = 0

    # ---------- الإظهار والإخفاء ----------
    def open(self):
        par = self.parentWidget()
        self.setGeometry(par.rect())
        # خلفية مغبّشة: لقطة للصفحة نصغّرها ثم نكبّرها بنعومة (أسرع وأثبت من تأثيرات Qt)
        try:
            self.bg = blur_pixmap(par.grab(), par.width(), par.height())
        except Exception:  # noqa
            self.bg = None
        self.ed.clear()
        self.update_results()
        self.show()
        self.raise_()
        self.ed.setFocus()

    def close_(self):
        self.hide()
        self.bg = None

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.place()

    def place(self):
        w = min(760, max(420, self.width() - 160))
        self.panel.setFixedWidth(w)
        lay = self.panel.layout()
        lay.activate()
        h = lay.totalHeightForWidth(w) if lay.hasHeightForWidth() else lay.totalSizeHint().height()
        self.panel.setFixedHeight(min(max(120, h), self.height() - 80))
        self.panel.move((self.width() - w) // 2, max(60, int(self.height() * 0.14)))

    def paintEvent(self, ev):
        p = QtGui.QPainter(self)
        if getattr(self, "bg", None) is not None:
            p.drawPixmap(0, 0, self.bg)
        p.fillRect(self.rect(), QtGui.QColor(0, 0, 0, 140))
        p.end()

    def mousePressEvent(self, ev):
        if not self.panel.geometry().contains(ev.position().toPoint()):
            self.close_()

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key.Key_Escape:
            self.close_()
        else:
            super().keyPressEvent(ev)

    def eventFilter(self, obj, ev):
        if obj is self.ed and ev.type() == QtCore.QEvent.Type.KeyPress:
            k = ev.key()
            if k == Qt.Key.Key_Escape:
                self.close_()
                return True
            if k in (Qt.Key.Key_Down, Qt.Key.Key_Up) and self.results:
                self.sel = (self.sel + (1 if k == Qt.Key.Key_Down else -1)) % len(self.results)
                self.paint_sel()
                return True
        return False

    # ---------- المحتوى ----------
    def clear_body(self):
        while self.bv.count():
            it = self.bv.takeAt(0)
            w = it.widget()
            if w:
                w.hide()
                w.deleteLater()
            elif it.layout():
                lay = it.layout()
                while lay.count():
                    x = lay.takeAt(0)
                    if x.widget():
                        x.widget().deleteLater()

    def header(self, title, btn_text=None, btn_icon=None, cb=None):
        h = QtWidgets.QHBoxLayout()
        h.addWidget(label(title, "spotHdr"))
        h.addStretch(1)
        if cb:
            b = button(btn_text or "", "spotLink", cb)
            if btn_icon:
                b.setIcon(make_icon(btn_icon, colors["muted"], 18))
            h.addWidget(b)
        self.bv.addLayout(h)

    def chips(self, items):
        box = QtWidgets.QWidget()
        sp = box.sizePolicy()
        sp.setHeightForWidth(True)
        box.setSizePolicy(sp)
        fl = FlowLayout(box, 10)
        for text, cb in items:
            b = button(text, "spotChip", cb)
            fl.addWidget(b)
        self.bv.addWidget(box)

    def update_results(self, *_):
        self.clear_body()
        self.results = []
        q = self.ed.text().strip().lower()
        items = lib_load()
        if not q:
            hist = [h for h in (cfg.get("search_hist") or []) if h][:10]
            if hist:
                self.header("سجل البحث", "", "trash", self.clear_hist)
                self.chips([(h, (lambda h=h: self.ed.setText(h))) for h in hist])
            import random
            pick, seen_n = [], set()
            for e in items:
                n = (e.get("name") or "").strip().lower()
                if os.path.exists(e.get("path", "")) and n not in seen_n:
                    seen_n.add(n)
                    pick.append(e)
            random.shuffle(pick)
            if pick:
                self.header("ألعاب من مكتبتك", "تحديث", "refresh", self.update_results)
                self.chips([(e.get("name") or game_name(e["path"]), (lambda p=e["path"]: self.go_game(p)))
                            for e in pick[:10]])
            if not hist and not pick:
                self.bv.addWidget(label("مكتبتك فارغة.", "muted"))
        else:
            hits = [e for e in items if q in (e.get("name") or "").lower()]
            hits.sort(key=lambda e: (not (e.get("name") or "").lower().startswith(q), (e.get("name") or "").lower()))
            if not hits:
                self.bv.addWidget(label("لا توجد لعبة بهذا الاسم في مكتبتك.", "muted"))
            for e in hits[:7]:
                r = QtWidgets.QFrame()
                r.setObjectName("spotRow")
                r.setCursor(Qt.CursorShape.PointingHandCursor)
                hl = QtWidgets.QHBoxLayout(r)
                hl.setContentsMargins(10, 8, 10, 8)
                hl.setSpacing(14)
                art = WideArt(8)
                art.setFixedSize(96, 54)
                art.set_image(find_wide(e, allow_net=False), e.get("name"))
                hl.addWidget(art)
                tv = QtWidgets.QVBoxLayout()
                tv.setSpacing(2)
                tv.addWidget(label(e.get("name") or "?", "setTitle"))
                st = game_status(e)[0]
                tv.addWidget(label(" · ".join(x for x in (e.get("label") or e.get("engine") or "", st) if x), "setDesc"))
                hl.addLayout(tv, 1)
                pb = button("▶ تشغيل", "playSmall", (lambda p=e["path"]: (self.remember(), self.close_(), self.main.play(p))))
                hl.addWidget(pb)
                r.mouseReleaseEvent = (lambda ev, p=e["path"]: self.go_game(p))
                self.bv.addWidget(r)
                self.results.append((r, e["path"]))
            self.sel = 0
            self.paint_sel()
        QtCore.QTimer.singleShot(0, self.place)

    def paint_sel(self):
        for i, (r, _p) in enumerate(self.results):
            r.setProperty("sel", "true" if i == self.sel else "false")
            repolish(r)

    def remember(self):
        q = self.ed.text().strip()
        if not q:
            return
        h = [x for x in (cfg.get("search_hist") or []) if x.lower() != q.lower()]
        cfg["search_hist"] = ([q] + h)[:10]
        save_cfg(cfg)

    def clear_hist(self):
        cfg["search_hist"] = []
        save_cfg(cfg)
        self.update_results()

    def go_game(self, p):
        self.remember()
        self.close_()
        self.main.open_game(p)

    def open_first(self):
        if self.results:
            self.go_game(self.results[self.sel][1])

class TileGrid(QtWidgets.QWidget):
    """شبكة أغلفة طولية 2:3: عدد الأعمدة وعرض الغلاف يتبعان عرض الصفحة فتملأ السطر كاملاً."""
    MINW, GAP = 168, 24

    def __init__(self):
        super().__init__()
        self.lay = QtWidgets.QGridLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setHorizontalSpacing(self.GAP)
        self.lay.setVerticalSpacing(28)
        self.items = []
        self.cols = 0
        self.tw = 0
        self.avail = None
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Preferred)

    def set_items(self, widgets):
        for w in self.items:
            self.lay.removeWidget(w)
            w.hide()
            w.deleteLater()
        self.items = list(widgets)
        self.cols = 0
        self.relayout()

    def relayout(self, avail=None):
        if avail is None:
            avail = self.avail() if getattr(self, "avail", None) else self.width()
        avail = int(avail or 0)
        minw = 210 if BIGMODE["on"] else self.MINW  # الشاشة الكبيرة: أغلفة تُرى من بعيد
        if avail > 50:
            cols = max(2, (avail + self.GAP) // (minw + self.GAP))
            tw = max(100, (avail - self.GAP * (cols - 1)) // cols)
        else:
            cols, tw = 3, minw
        if cols == self.cols and tw == self.tw and self.lay.count() == len(self.items):
            return
        self.cols, self.tw = cols, tw
        for w in self.items:
            self.lay.removeWidget(w)
        for i, w in enumerate(self.items):
            w.set_width(tw)
            self.lay.addWidget(w, i // cols, i % cols, Qt.AlignmentFlag.AlignTop)
            w.show()
        for c in range(cols + 1):
            self.lay.setColumnStretch(c, 0)
        self.lay.setColumnStretch(cols, 1)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.relayout()


def portrait_cover(path, w, h, name, r=12):
    """غلاف طولي من أي صورة: العريضة تظهر كاملة في الوسط فوق نسخة ضبابية منها، بدل قص أطرافها.
    وبلا صورة: لون هادئ من اسم اللعبة، واسمها عليه إن اتسع."""
    import hashlib
    pm = QtGui.QPixmap(path) if path else QtGui.QPixmap()
    if not pm.isNull() and pm.width() < pm.height():
        return make_cover(path, w, h, name, "")
    out = QtGui.QPixmap(w, h)
    out.fill(Qt.GlobalColor.transparent)
    p = QtGui.QPainter(out)
    p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
    clip = QtGui.QPainterPath()
    clip.addRoundedRect(QtCore.QRectF(0, 0, w, h), r, r)
    p.setClipPath(clip)
    if pm.isNull():
        hue = int(hashlib.md5((name or "?").encode("utf-8")).hexdigest()[:4], 16) % 360
        gr = QtGui.QLinearGradient(0, 0, 0, h)
        gr.setColorAt(0, QtGui.QColor.fromHsv(hue, 95, 112))
        gr.setColorAt(1, QtGui.QColor.fromHsv(hue, 105, 62))
        p.fillRect(0, 0, w, h, gr)
        if w >= 120:
            f = p.font()
            f.setPixelSize(max(13, w // 11))
            f.setWeight(QtGui.QFont.Weight.Medium)
            p.setFont(f)
            p.setPen(QtGui.QColor(255, 255, 255, 215))
            p.drawText(QtCore.QRectF(14, 0, w - 28, h * 0.8),
                       int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap), name or "")
        p.end()
        return out
    s = pm.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
    p.drawPixmap(0, 0, blur_pixmap(s.copy((s.width() - w) // 2, (s.height() - h) // 2, w, h), w, h, 20))
    p.fillRect(0, 0, w, h, QtGui.QColor(15, 16, 20, 120))
    m = pm.scaledToWidth(w, Qt.TransformationMode.SmoothTransformation)
    p.drawPixmap(0, (h - m.height()) // 2, m)
    p.end()
    return out


class StoreDelegate(QtWidgets.QStyledItemDelegate):
    """غلاف لعبة من المنصات: الصورة، ثم الاسم، ثم الحالة والمنصة. المختارة بإطار ذهبي وزر الإجراء على غلافها."""
    def __init__(self, grid):
        super().__init__(grid)
        self.grid = grid
        self.pms = collections.OrderedDict()

    def cover(self, g, w, h):
        path, done = store_cover_cached(g)
        if not path and g.get("entry"):
            path = find_cover(g["entry"], allow_net=False)
        if not done:
            self.grid.main.stores_want_art(g)
        dpr = self.grid.devicePixelRatioF()
        key = (g["key"], path, w, dpr)
        pm = self.pms.get(key)
        if pm is None:
            pm = portrait_cover(path, round(w * dpr), round(h * dpr), g["title"], round(12 * dpr))
            pm.setDevicePixelRatio(dpr)
            self.pms[key] = pm
            while len(self.pms) > 160:
                self.pms.popitem(last=False)
        else:
            self.pms.move_to_end(key)
        return pm

    def art_rect(self, cell):
        gap = self.grid.GAP
        w = cell.width() - gap
        return QtCore.QRect(cell.x() + gap // 2, cell.y() + 5, w, int(w * self.grid.RATIO))

    def btn_rect(self, cell):
        a = self.art_rect(cell)
        h = 48 if BIGMODE["on"] else 40
        return QtCore.QRect(a.x() + 12, a.bottom() - h - 11, a.width() - 24, h)

    def paint(self, p, opt, idx):
        g = self.grid.game(idx)
        if not g:
            return
        a = self.art_rect(opt.rect)
        p.save()
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(a.topLeft(), self.cover(g, a.width(), a.height()))
        on = self.grid.currentIndex() == idx
        if on:
            p.setPen(QtGui.QPen(QtGui.QColor(colors["accent"]), 4 if BIGMODE["on"] else 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            k = 2 if BIGMODE["on"] else 1  # داخل حدود الغلاف: خارجها يُقص عند حافة الصفحة
            p.drawRoundedRect(QtCore.QRectF(a).adjusted(k, k, -k, -k), 12, 12)
        big = BIGMODE["on"]
        f = QtGui.QFont(self.grid.font())
        badge = self.grid.badge(g)
        if badge:
            f.setPixelSize(14 if big else 12)
            p.setFont(f)
            bw = QtGui.QFontMetrics(f).horizontalAdvance(badge) + 20
            br = QtCore.QRectF(a.right() - bw - 9, a.y() + 10, bw, 30 if big else 26)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QtGui.QColor(25, 27, 32, 220))
            p.drawRoundedRect(br, br.height() / 2, br.height() / 2)
            p.setPen(QtGui.QColor(colors["ok"]))
            p.drawText(br, int(Qt.AlignmentFlag.AlignCenter), badge)
        if on or self.grid.hover == idx.row():
            b = QtCore.QRectF(self.btn_rect(opt.rect))
            busy = g["key"] in self.grid.main.stores_busy
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QtGui.QColor(colors["panel3"] if busy else "#EBEBEB"))
            p.drawRoundedRect(b, 12, 12)
            f.setPixelSize(16 if big else 14)
            f.setWeight(QtGui.QFont.Weight.DemiBold)
            p.setFont(f)
            p.setPen(QtGui.QColor(colors["text"] if busy else "#141414"))
            fm = QtGui.QFontMetrics(f)
            p.drawText(b, int(Qt.AlignmentFlag.AlignCenter), fm.elidedText(
                self.grid.action_text(g), Qt.TextElideMode.ElideRight, int(b.width()) - 16))
        al = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute
        f.setPixelSize(18 if big else 15)
        f.setWeight(QtGui.QFont.Weight.Medium)
        p.setFont(f)
        p.setPen(QtGui.QColor(colors["text"]))
        fm = QtGui.QFontMetrics(f)
        y = a.bottom() + 9
        ver = fm.elidedText(g.get("ver") or "", Qt.TextElideMode.ElideRight, a.width() // 3)
        vw = fm.horizontalAdvance(ver) + 10 if ver else 0
        p.drawText(QtCore.QRect(a.x() + vw, y, a.width() - vw, fm.height()), int(al | Qt.AlignmentFlag.AlignRight),
                   fm.elidedText(g["title"], Qt.TextElideMode.ElideRight, a.width() - vw))
        if ver:
            p.setPen(QtGui.QColor(colors["muted"]))
            p.drawText(QtCore.QRect(a.x(), y, vw, fm.height()), int(al | Qt.AlignmentFlag.AlignLeft), ver)
        y += fm.height() + 3
        f.setPixelSize(15 if big else 12)
        f.setWeight(QtGui.QFont.Weight.Normal)
        p.setFont(f)
        fm = QtGui.QFontMetrics(f)
        store, stone = self.grid.side(g)
        sw = fm.horizontalAdvance(store)
        p.setPen(QtGui.QColor(colors[stone]))
        p.drawText(QtCore.QRect(a.x(), y, sw + 2, fm.height()), int(al | Qt.AlignmentFlag.AlignLeft), store)
        txt, tone = self.grid.status(g)
        p.setPen(QtGui.QColor(colors.get(tone) or colors["muted"]))
        room = a.width() - sw - 10
        p.drawText(QtCore.QRect(a.right() + 1 - room, y, room, fm.height()), int(al | Qt.AlignmentFlag.AlignRight),
                   fm.elidedText(txt, Qt.TextElideMode.ElideRight, room))
        p.restore()

    def sizeHint(self, opt, idx):
        return self.grid.gridSize()


class StoreGrid(QtWidgets.QListWidget):
    """شبكة ألعاب المنصات: بطولها الكامل داخل الصفحة، والصفحة كلها تتحرك (لا شريط تمرير ثانٍ داخلها)."""
    GAP, RATIO = 24, 1.5

    def __init__(self, main):
        super().__init__()
        self.main, self.hover = main, -1
        self.setObjectName("storesGrid")
        self.setViewMode(QtWidgets.QListView.ViewMode.IconMode)
        self.setResizeMode(QtWidgets.QListView.ResizeMode.Adjust)
        self.setMovement(QtWidgets.QListView.Movement.Static)
        self.setUniformItemSizes(True)
        self.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.dele = self.delegate()
        self.setItemDelegate(self.dele)

    def delegate(self):
        return StoreDelegate(self)

    def area(self):
        return self.main.lib_scroll

    def minw(self):
        return 210 if BIGMODE["on"] else TileGrid.MINW

    def game(self, idx):
        return self.main.stores_games.get(idx.data(Qt.ItemDataRole.UserRole))

    def action_text(self, g):
        return self.main.stores_action_text(g)

    def act(self, g):
        self.main.store_action(g)

    def menu(self, pos):
        self.main.stores_menu(pos, self)

    def status(self, g):
        return self.main.stores_status(g)

    def side(self, g):
        return STORE_NAMES[g["store"]], "faint"

    def badge(self, g):
        return ""

    def relayout(self, avail):
        """avail: عرض الصفحة. يعيد الطول الكامل للشبكة."""
        big = BIGMODE["on"]
        cols = max(2, (avail + self.GAP) // (self.minw() + self.GAP))
        cw = (avail + self.GAP - 1) // cols  # -1: عرض يساوي الشبكة تماماً ينقل Qt آخر عمود للسطر التالي
        ch = int((cw - self.GAP) * self.RATIO) + (72 if big else 60) + 22
        if self.gridSize() != QtCore.QSize(cw, ch):
            self.setGridSize(QtCore.QSize(cw, ch))
        return ((self.count() + cols - 1) // cols) * ch + 4

    def scrollTo(self, idx, hint=QtWidgets.QAbstractItemView.ScrollHint.EnsureVisible):
        pad = getattr(self.main, "pad", None)
        if pad is not None and idx.isValid() and pad.cur is self:
            r = self.visualRect(idx)
            pad._follow(self.area(), self, r)

    def fill(self, games):
        """يملأ الشبكة بالألعاب ويبقي المختارة منها."""
        cur = self.currentItem()
        sel = cur.data(Qt.ItemDataRole.UserRole) if cur is not None else None
        self.setUpdatesEnabled(False)
        self.clear()
        for g in games:
            it = QtWidgets.QListWidgetItem(g["title"])
            it.setData(Qt.ItemDataRole.UserRole, g["key"])
            it.setToolTip(self.main.stores_item_tip(g))
            self.addItem(it)
            if g["key"] == sel:
                self.setCurrentItem(it)
        self.setUpdatesEnabled(True)

    def wheelEvent(self, ev):
        ev.ignore()  # الصفحة هي التي تتحرك

    def _over(self, pos):
        idx = self.indexAt(pos)
        return idx if idx.isValid() and self.dele.art_rect(self.visualRect(idx)).contains(pos) else None

    def mouseMoveEvent(self, ev):
        super().mouseMoveEvent(ev)
        idx = self._over(ev.position().toPoint())
        row = idx.row() if idx is not None else -1
        if row != self.hover:
            self.hover = row
            self.setCursor(Qt.CursorShape.PointingHandCursor if row >= 0 else Qt.CursorShape.ArrowCursor)
            self.viewport().update()

    def leaveEvent(self, ev):
        super().leaveEvent(ev)
        self.hover = -1
        self.viewport().update()

    def mouseReleaseEvent(self, ev):
        super().mouseReleaseEvent(ev)
        pos = ev.position().toPoint()
        idx = self._over(pos)
        if ev.button() == Qt.MouseButton.LeftButton and idx is not None \
                and self.dele.btn_rect(self.visualRect(idx)).contains(pos):
            self.act(self.game(idx))


class OwnedGrid(StoreGrid):
    """ألعاب حساباتك غير المثبتة داخل المكتبة: الضغط على اللعبة يفتح صفحتها، وزر الغلاف ينزّلها."""
    def mouseReleaseEvent(self, ev):
        pos = ev.position().toPoint()
        idx = self._over(pos)
        g = self.game(idx) if idx is not None and ev.button() == Qt.MouseButton.LeftButton else None
        on_btn = g and self.dele.btn_rect(self.visualRect(idx)).contains(pos)
        super().mouseReleaseEvent(ev)
        if g and not on_btn:
            self.main.owned_open(g)

    def keyPressEvent(self, ev):  # Enter. لا itemActivated: على الماك ضغطتان لا ضغطة، فكانت الضغطة لا تفتح شيئاً
        it = self.currentItem()
        if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and it is not None:
            self.main.owned_open(self.main.stores_games.get(it.data(Qt.ItemDataRole.UserRole)))
            return
        super().keyPressEvent(ev)


class StoreGridHost(QtWidgets.QWidget):
    """يمد الشبكة نصف فراغ من كل جهة، فيقع أول غلاف وآخر غلاف على حافتي الصفحة تماماً."""
    def __init__(self, grid):
        super().__init__()
        self.grid = grid
        grid.setParent(self)

    def fit(self):
        h = self.grid.relayout(self.width())
        self.setFixedHeight(h)
        self.grid.setGeometry(-self.grid.GAP // 2, 0, self.width() + self.grid.GAP, h)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.fit()


class ShopDelegate(StoreDelegate):
    """لعبة في متجر F95zone أو itch.io: صورة عريضة كما في الموقع."""
    def cover(self, g, w, h):
        path = self.grid.main.shop_art(g["image"], g.get("image2") or "")
        dpr = self.grid.devicePixelRatioF()
        key = (g["key"], path, w, dpr)
        pm = self.pms.get(key)
        if pm is None:
            pm = wide_cover(path, round(w * dpr), round(h * dpr), g["title"], round(12 * dpr))
            pm.setDevicePixelRatio(dpr)
            self.pms[key] = pm
            while len(self.pms) > 160:
                self.pms.popitem(last=False)
        else:
            self.pms.move_to_end(key)
        return pm


def wide_cover(path, w, h, name, r):
    """صورة تملأ مساحة عريضة بزوايا دائرية، أو لون هادئ باسم اللعبة."""
    pm = QtGui.QPixmap(path) if path else QtGui.QPixmap()
    if pm.isNull():
        return portrait_cover(None, w, h, name, r)
    out = QtGui.QPixmap(w, h)
    out.fill(Qt.GlobalColor.transparent)
    p = QtGui.QPainter(out)
    p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    clip = QtGui.QPainterPath()
    clip.addRoundedRect(QtCore.QRectF(0, 0, w, h), r, r)
    p.setClipPath(clip)
    s = pm.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
    p.drawPixmap((w - s.width()) // 2, (h - s.height()) // 2, s)
    p.end()
    return out


class ShopGrid(StoreGrid):
    """شبكة المتجر: صور 16:9، والضغط على اللعبة يفتح صفحتها داخل البرنامج."""
    GAP, RATIO = 22, 0.5625

    def delegate(self):
        return ShopDelegate(self)

    def area(self):
        return self.main.shop_scroll

    def minw(self):
        return 280 if BIGMODE["on"] else 250

    def game(self, idx):
        return self.main.shop_items.get(idx.data(Qt.ItemDataRole.UserRole))

    def action_text(self, g):
        return self.main.shop_action_text(g)

    def act(self, g):
        self.main.shop_download(g)

    def mouseReleaseEvent(self, ev):
        pos = ev.position().toPoint()
        idx = self._over(pos)
        g = self.game(idx) if idx is not None and ev.button() == Qt.MouseButton.LeftButton else None
        on_btn = g and self.dele.btn_rect(self.visualRect(idx)).contains(pos)
        super().mouseReleaseEvent(ev)
        if g and not on_btn:
            self.main.shop_open_game(g)

    def menu(self, pos):
        self.main.shop_menu(pos)

    def status(self, g):
        bits = [g.get("engine") or g.get("genre") or "", g.get("when") or g.get("dev") or ""]
        if g["shop"] in ("steam", "gog"):
            bits = [shop_rate(g), g.get("genre") or g.get("when") or ""]
        return "، ".join(x for x in bits if x), "muted"

    def side(self, g):
        if g["shop"] in ("steam", "gog"):  # السعر هو ما يُنظر إليه هنا، والتقييم بجانب التاريخ
            return shop_price(g), "accent"
        return shop_rate(g) or g.get("price") or "", "accent"

    def badge(self, g):
        return "في مكتبتك" if self.main.shop_entry(g) else "تملكها" if g["key"] in self.main.stores_games else ""


class ReadyCard(QtWidgets.QFrame):
    """لعبة ثبّتها متجرها ولم تدخل المكتبة: غلاف صغير واسمها ومتجرها وزر «عرّب». الضغط على البطاقة يضيفها ويفتح صفحتها."""
    def __init__(self, main, g):
        super().__init__()
        self.main, self.g = main, g
        self.setObjectName("readyCard")
        h = QtWidgets.QHBoxLayout(self)
        h.setContentsMargins(14, 14, 14, 14)
        h.setSpacing(16)
        self.art = QtWidgets.QLabel()
        self.art.setFixedSize(58, 88)
        h.addWidget(self.art)
        v = QtWidgets.QVBoxLayout()
        v.setSpacing(2)
        v.addStretch(1)
        self.nm = label("", "readyName")
        self.nm.setToolTip(g["title"])
        src = label(STORE_NAMES[g["store"]], "acctSub")
        for w in (self.nm, src):
            w.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
            w.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Preferred)
            v.addWidget(w)
        v.addStretch(1)
        h.addLayout(v, 1)
        self.go_b = button("عرّب", "accentPill", lambda: main.stores_arabize(g))
        self.go_b.setAccessibleName("عرّب %s" % g["title"])
        h.addWidget(self.go_b)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sync_art()

    def mouseReleaseEvent(self, ev):
        super().mouseReleaseEvent(ev)
        if ev.button() == Qt.MouseButton.LeftButton and self.rect().contains(ev.position().toPoint()):
            self.main.store_action(self.g)

    def sync_art(self):
        g = self.g
        path, done = store_cover_cached(g)
        if not done:
            self.main.stores_want_art(g)
        d = self.devicePixelRatioF()
        pm = portrait_cover(path, round(58 * d), round(88 * d), g["title"], round(10 * d))
        pm.setDevicePixelRatio(d)
        self.art.setPixmap(pm)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.nm.ensurePolished()
        self.nm.setText(self.nm.fontMetrics().elidedText(self.g["title"], Qt.TextElideMode.ElideRight, max(40, self.nm.width())))


def tile_state(main, it):
    """حالة اللعبة تحت غلافها: (النص، لونه، نسبة الخط، رمادي؟)."""
    p = os.path.abspath(it.get("path") or "")
    if getattr(main, "busy", False) and getattr(main, "job_root", None) and os.path.abspath(main.job_root) == p:
        d, n = getattr(main, "job_prog", (0, 0))
        return ("يُعرّب الآن" + (" %d٪" % (d * 100 // n) if n else ""), "accent", d / n if n else 0.0, False)
    st, tone = game_status(it)
    total, done = it.get("total") or 0, it.get("done") or 0
    ratio = done / total if total else 0.0
    if p in [os.path.abspath(x) for x in getattr(main, "jq", [])]:
        return "في الانتظار", "faint", ratio, True
    if tone == "ok":
        return "معرّبة", "ok", 1.0, False
    if tone == "warn":
        return "معرّبة " + st.replace("%", "٪"), "accent", ratio, False
    if tone == "info":
        return st, "muted", ratio or 1.0, bool(it.get("original"))
    return ("لم تُعرّب" if tone == "plain" else st), ("faint" if tone == "plain" else "bad"), 0.0, True


SOURCE_SHOWN = {"تطبيقات الماك": "تطبيقات macOS"}  # قيمة محفوظة في مكتبة اللاعب ← ما يُعرض


def game_source_name(it):
    """اسم المصدر كما يظهر تحت الغلاف وفي تبويبات المكتبة."""
    src = str(it.get("source") or "")
    if "gamehub" in src.lower():
        return "GameHub"
    if "f95zone" in ((it.get("page_url") or "") + src).lower():
        return "F95zone"
    k = game_store_kind(it)
    return STORE_NAMES[k] if k else (SOURCE_SHOWN.get(src, src) or "جهازي")


def game_store_kind(it):
    """منصة اللعبة لشعار الغلاف: steam / itch / gog / epic / amazon، أو None."""
    src = str(it.get("source") or "").lower()
    p = str(it.get("path") or "").lower().replace("\\", "/")
    if it.get("appid") or "steamapps" in p:
        return "steam"
    for k, keys in (("itch", ("itch",)), ("gog", ("gog",)), ("epic", ("epic", "legendary")), ("amazon", ("amazon",))):
        if any(x in src for x in keys) or any(("/%s" % x) in p for x in keys):
            return k
    return None

class Tile(QtWidgets.QFrame):
    """بطاقة لعبة: غلاف طولي 2:3، ثم الاسم وخط التقدّم والحالة والمصدر. ضغطة تفتح صفحتها، والزر الأيمن قائمتها."""
    ART = WideArt

    def __init__(self, main, it):
        super().__init__()
        self.main, self.it = main, it
        self.path = it.get("path", "")
        self.setObjectName("gcard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(it.get("name", "") + ("\n%d أجزاء — تختار الجزء عند التشغيل" % it["_parts"]
                                              if it.get("_parts", 1) > 1 else ""))
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.art = self.ART(12)
        v.addWidget(self.art)
        v.addSpacing(4)
        self.nm = QtWidgets.QLabel()
        self.nm.setObjectName("cardName")
        self.nm.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
        v.addWidget(self.nm)
        self.line = ProgressLine(2)
        v.addWidget(self.line)
        row = QtWidgets.QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self.st_lbl = label("", "cardState")
        row.addWidget(self.st_lbl, 1)
        self.src_lbl = label(game_source_name(it), "cardSource")
        row.addWidget(self.src_lbl)
        v.addLayout(row)
        self.sync_state()
        self.run_pill = pill("●  قيد التشغيل", "run")
        self.run_pill.setParent(self.art)
        self.run_pill.adjustSize()
        self.run_pill.move(12, 12)
        self.run_pill.hide()
        self.nver_pill = None
        if it.get("new_ver"):
            self.nver_pill = pill("⬆  v%s" % it["new_ver"], "ok")
            self.nver_pill.setParent(self.art)
            self.nver_pill.setToolTip("نسخة جديدة متوفرة في صفحة اللعبة")
            self.nver_pill.adjustSize()
        self.fresh_b = None
        if it.get("dl_fresh") and game_status(it)[1] == "plain":  # اكتمل تنزيلها الآن: التعريب بضغطة من البطاقة
            self.fresh_b = button("عرّب الآن", "accentPill", lambda: self.main.arabize_fresh(self.path))
            self.fresh_b.setParent(self.art)
            self.fresh_b.setAccessibleName("عرّب %s" % it.get("name", ""))
            self.fresh_b.adjustSize()
        self.set_width(TileGrid.MINW)
        c0 = find_cover(it, allow_net=False) or find_wide(it, allow_net=False)
        if not c0 and time.time() - (it.get("cover_tried") or 0) > 86400:
            self.art.start_skeleton()  # الصورة في الطريق: هيكل متلألئ بدل الفراغ
        self.set_cover(c0)
        self.set_running(self.path in self.main.running)

    def set_width(self, w):
        h = int(w * 1.5)
        self.art.setFixedSize(w, h)
        for lb in (self.nm, self.st_lbl):
            lb.ensurePolished()  # خط الاسم من الأنماط (أعرض): بدونه يُقصّ بعرض خط أصغر فيُقطع أول الاسم
        nh, sh = self.nm.fontMetrics().height(), self.st_lbl.fontMetrics().height()
        self.setFixedSize(w, h + nh + sh + 2 + 4 + 6 * 4 + 2)
        if getattr(self, "nver_pill", None) is not None:
            self.nver_pill.move(w - self.nver_pill.width() - 10, 10)
        if getattr(self, "fresh_b", None) is not None:
            self.fresh_b.move((w - self.fresh_b.width()) // 2, h - self.fresh_b.height() - 12)
        nm = self.it.get("_display") or self.it.get("name", "?")
        if self.it.get("_parts", 1) > 1:
            nm = "%s  ·  %d أجزاء" % (nm, self.it["_parts"])
        self.nm.setText(self.nm.fontMetrics().elidedText(nm, Qt.TextElideMode.ElideRight, w))

    def sync_state(self):
        try:
            txt, col, ratio, grey = tile_state(self.main, self.it)
            self.st_lbl.setText(txt)
            if self.st_lbl.property("tone") != col:
                self.st_lbl.setProperty("tone", col)
                repolish(self.st_lbl)
            self.line.setRange(0, 1000)
            self.line.setValue(int(ratio * 1000))
            self.line.set_waiting(grey)
        except RuntimeError:
            pass

    def set_cover(self, path):
        try:
            self.art.set_image(path, self.it.get("name"))
        except RuntimeError:
            pass  # حُذفت البطاقة قبل وصول الصورة

    def set_running(self, on):
        try:
            self.run_pill.setVisible(bool(on))
        except RuntimeError:
            pass

    def _can_quick_play(self):
        return os.path.exists(self.path) and self.path not in self.main.running

    def _on_play_mark(self, pt):
        if not self.art.play_mark:
            return False
        d = max(28, min(64, self.art.height() // 3))
        c = self.art.geometry().center()
        return (pt.x() - c.x()) ** 2 + (pt.y() - c.y()) ** 2 <= (d / 2 + 6) ** 2

    def enterEvent(self, e):
        self.art.hover = True
        self._enter_t = time.time()
        try:
            self.art.pm is not None and self.main.ambient(self.art.pm)
        except Exception:  # noqa
            pass
        quick = self._can_quick_play()
        self.art.play_mark = quick  # تشغيل سريع من البطاقة مثل منصات الألعاب
        self.art.dim = 55 if quick else 0
        self.art.animate_hover(True)

    def leaveEvent(self, e):
        self.art.hover = False
        try:
            QtCore.QTimer.singleShot(250, lambda m=self.main: not any(
                getattr(t, "art", None) is not None and t.art.hover for t in list(getattr(m, "tiles", {}).values()))
                and m.ambient(None))
        except Exception:  # noqa
            pass
        self.art.play_mark = False
        self.art.dim = 0
        self.art.animate_hover(False)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            pt = e.position().toPoint()
            # التشغيل السريع فقط بعد ظهور زره بوضوح (لا ضغطة عابرة تمر على منتصف البطاقة فتشغّل اللعبة)
            if self._on_play_mark(pt) and self._can_quick_play() and \
                    time.time() - getattr(self, "_enter_t", 0) >= 0.45:
                self.art.play_mark = False
                self.art.dim = 0
                self.art.update()
                QtCore.QTimer.singleShot(0, lambda p=self.path: self.main.play(p))
            else:
                QtCore.QTimer.singleShot(0, lambda p=self.path: self.main.open_game(p))

    def build_menu(self):
        return self.main.build_game_menu(self.path, self.it)

    def contextMenuEvent(self, e):
        m = self.build_menu()
        m.exec(e.globalPos())
        m.deleteLater()

def image_tone(img):
    """اللون الغالب في صورة (QImage أو QPixmap) مشبّعاً قليلاً ليصلح توهّجاً خلف الصفحة، أو None."""
    try:
        if isinstance(img, QtGui.QPixmap):
            img = img.toImage()
        if img is None or img.isNull():
            return None
        # عينة صغيرة أولاً: تنعيم إطار 1080p كاملاً إلى نقطة واحدة كان يوقف الفيديو لحظة كل ثانية
        c = img.scaled(48, 27, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation) \
            .scaled(1, 1, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).pixelColor(0, 0)
        h, s, v, _ = c.getHsv()
        return QtGui.QColor.fromHsv(max(0, h), min(255, int(s * 1.25) + 20), min(255, max(120, v)))
    except Exception:  # noqa
        return None


class StorageBar(QtWidgets.QWidget):
    """شريط المساحة المقسّم بالألوان (نسخ أصلية، ذاكرة الترجمة، الصور…)، ويتمدد بحركة ناعمة عند التحديث."""
    def __init__(self):
        super().__init__()
        self.setFixedHeight(10)
        self.segs, self.k = [], 1.0
        self._an = None

    def set_segments(self, segs):
        self.segs = [(max(0, n), c) for n, c in segs if n]
        if self._an is None:
            self._an = QtCore.QVariantAnimation(self)
            self._an.setDuration(600)
            self._an.setEasingCurve(QtCore.QEasingCurve.Type.OutQuart)
            self._an.valueChanged.connect(lambda v: (setattr(self, "k", float(v)), self.update()))
        self._an.stop()
        self._an.setStartValue(0.0)
        self._an.setEndValue(1.0)
        self._an.start()

    def paintEvent(self, ev):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        r = QtCore.QRectF(self.rect())
        path = QtGui.QPainterPath()
        path.addRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setClipPath(path)
        p.fillRect(r, QtGui.QColor(128, 128, 128, 50))
        tot = sum(n for n, _c in self.segs) or 1
        rtl = self.isRightToLeft()
        x = r.width() if rtl else 0.0
        for n, c in self.segs:
            w = r.width() * n / tot * self.k
            x0 = x - w if rtl else x
            p.fillRect(QtCore.QRectF(x0, 0, max(w - 2, 1), r.height()), QtGui.QColor(c))
            x = x0 if rtl else x + w
        p.end()


class AmbientBody(QtWidgets.QWidget):
    """خلفية صفحة اللعبة: توهّج بلون المشهد الحالي (صورة أو فيديو) ينتقل بنعومة مع كل تغيير، مثل GameHub."""
    def __init__(self):
        super().__init__()
        self.color = None
        self._an = None

    def set_tone(self, c, ms=900):
        if c is None:
            return
        try:
            if self.color is None or not self.isVisible():
                self.color = QtGui.QColor(c)
                self.update()
                return
            c = QtGui.QColor(c)
            cur = self._an.endValue() if self._an is not None and \
                self._an.state() == QtCore.QAbstractAnimation.State.Running else self.color
            if abs(cur.red() - c.red()) + abs(cur.green() - c.green()) + abs(cur.blue() - c.blue()) < 24:
                return  # لون قريب: لا نعيد رسم الصفحة كلها 60 مرة في الثانية بلا فرق يُرى (أثناء الفيديو)
            if self._an is None:
                self._an = QtCore.QVariantAnimation(self)
                self._an.setEasingCurve(QtCore.QEasingCurve.Type.InOutQuad)
                self._an.valueChanged.connect(self._step)
            self._an.stop()
            self._an.setDuration(ms)
            self._an.setStartValue(QtGui.QColor(self.color))
            self._an.setEndValue(QtGui.QColor(c))
            self._an.start()
        except RuntimeError:
            pass

    def _step(self, v):
        try:
            self.color = QtGui.QColor(v)
            self.update()
        except RuntimeError:
            pass

    def eventFilter(self, o, ev):
        # الترتيب يتبع عرض مساحة العرض لا عرض الصفحة: الصفحة لا تنزل تحت أدنى عرض لمحتواها، فكانت لا تعلم أن
        # النافذة ضاقت وتبقى بعمودين يُقصّ ثانيهما
        try:
            if ev.type() == QtCore.QEvent.Type.Resize and getattr(self, "on_width", None) is not None \
                    and ev.size() != ev.oldSize():
                self.on_width(ev.size().width())
        except RuntimeError:  # صفحة تُستبدل الآن
            pass
        return False

    def paintEvent(self, ev):
        if self.color is None or cfg.get("theme", "dark") == "light" or not cfg.get("ambient", False):
            return
        p = QtGui.QPainter(self)
        w, h = self.width(), self.height()
        g = QtGui.QRadialGradient(QtCore.QPointF(w * 0.42, 0), max(w, 600) * 0.75)
        c = self.color
        g.setColorAt(0.0, QtGui.QColor(c.red(), c.green(), c.blue(), 115))
        g.setColorAt(0.55, QtGui.QColor(c.red(), c.green(), c.blue(), 36))
        g.setColorAt(1.0, QtGui.QColor(0, 0, 0, 0))
        p.fillRect(QtCore.QRect(0, 0, w, min(h, int(max(w, 600) * 0.8))), QtGui.QBrush(g))
        p.end()


class MediaStage(QtWidgets.QWidget):
    """معرض صفحة اللعبة: صورة كبيرة 16:9، وداخلها صف مصغّرات للصور والمقاطع آخره يوتيوب، يظهر حين تقف
    بالمؤشر على الصورة (وفي الشاشة الكبيرة يبقى ظاهراً: لا مؤشر مع يد التحكم)."""
    def __init__(self, main, items, name, path=None):
        super().__init__()
        self.main, self.name, self.items, self.path = main, name, list(items), path
        self.n_hidden = 0
        self.max_h = 620
        self.cur = -1
        self.player = self.video = self.audio = None
        self.art = WideArt(18)
        self.art.contain = True
        self.art.setParent(self)
        self.art.setCursor(Qt.CursorShape.PointingHandCursor)
        self.art.mousePressEvent = lambda e: self.toggle_video()  # ضغطة على الفيديو: إيقاف مؤقت / استئناف
        self.strip = QtWidgets.QScrollArea(self)
        self.strip.setObjectName("thumbStrip")
        self.strip.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self.strip.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.strip.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.strip.setWidgetResizable(True)
        holder = QtWidgets.QWidget()
        holder.setObjectName("thumbHolder")
        self.tl = QtWidgets.QHBoxLayout(holder)
        self.tl.setContentsMargins(0, 0, 0, 0)
        self.tl.setSpacing(10)
        self.thumbs = []
        for i, it in enumerate(self.items):
            t = WideArt(10)
            t.setCursor(Qt.CursorShape.PointingHandCursor)
            t.set_image(it.get("thumb_local"), name)
            t.play_mark = it.get("kind") == "video"
            t.setToolTip("مقطع: " + (it.get("title") or "") if t.play_mark else "")
            t.mousePressEvent = lambda e, i=i: (self.select(i) if e.button() == Qt.MouseButton.LeftButton else None)
            t.contextMenuEvent = lambda e, i=i: self.item_menu(i, e.globalPos())
            self.tl.addWidget(t)
            self.thumbs.append(t)
        self.tile_btns = []
        if path and not self.items:
            b = button(" إضافة صور", "thumbTile", lambda: self.main.media_add(self.path),
                       "أضف صوراً من جهازك إلى معرض هذه اللعبة")
            b.setIcon(make_icon("plus", colors["muted"], 16))
            self.tile_btns.append(b)
        if path:
            b = button(" YouTube", "thumbTile", self.open_youtube, "مقاطع هذه اللعبة على YouTube")
            b.setIcon(make_icon("youtube", colors["muted"], 16))
            self.tile_btns.append(b)
        for b in self.tile_btns:
            self.tl.addWidget(b)
        self.tl.addStretch(1)
        self.strip.setWidget(holder)
        self.strip_on = len(self.items) > 1 or bool(path)  # له ما يعرضه
        self.strip.setVisible(self.strip_on and BIGMODE["on"])
        self.art.contextMenuEvent = lambda e: self.item_menu(self.cur, e.globalPos())
        # سهما التنقل وعدّاد «2 / 9» فوق الصورة
        self.nav_btns = []
        for _ in range(2):  # شكل كل سهم ووجهته من مكانه على الشاشة (resizeEvent و nav_dir)
            b = QtWidgets.QToolButton(self)
            b.setObjectName("galNav")
            b.setIconSize(QtCore.QSize(18, 18))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedSize(34, 34)
            b.setStyleSheet("QToolButton#galNav{background:rgba(0,0,0,0.38);color:white;border:none;border-radius:17px;"
                            "font-size:20px;}QToolButton#galNav:hover{background:rgba(0,0,0,0.6);}")
            b.clicked.connect(lambda *_, b=b: self.step(self.nav_dir(b)))
            b.hide()  # يظهران عند الوقوف على الصورة
            self.nav_btns.append(b)
        self.counter = QtWidgets.QLabel(self)
        self.counter.setObjectName("galCount")
        self.counter.setStyleSheet("QLabel#galCount{background:rgba(0,0,0,0.38);color:white;border-radius:9px;"
                                   "padding:1px 8px;font-size:11px;}")
        self.counter.hide()
        self.vid_lbl = QtWidgets.QLabel(self)  # «العرض الدعائي، 1:42» فوق المقطع
        self.vid_lbl.setObjectName("vidLbl")
        self.vid_lbl.setTextFormat(Qt.TextFormat.PlainText)
        self.vid_lbl.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.vid_lbl.hide()
        self.hold_until = 0.0
        self.vtick = QtCore.QTimer(self)  # يسأل عن آخر إطار (video_step) ما دام مقطع يعمل
        self.vtick.setTimerType(Qt.TimerType.PreciseTimer)
        self.vtick.setInterval(16)
        self.vtick.timeout.connect(self.video_step)
        self.select(0, user=False)
        # عرض الصور تلقائياً واحدة تلو الأخرى (يتوقف عند مرور الفأرة، أو بعد اختيارك صورة، أو أثناء مقطع)
        self.auto = QtCore.QTimer(self)
        self.auto.setInterval(6000)
        self.auto.timeout.connect(self.auto_next)
        if sum(1 for it in self.items if it.get("kind") != "video") > 1:
            self.auto.start()
        # المقطع الأول يبدأ وحده بلا صوت بعد ثانيتين (مثل GameHub)، وضغطة عليه تشغّل الصوت
        self._muted_auto = False
        vids = [i for i, it in enumerate(self.items)
                if it.get("kind") == "video" and it.get("url") and (not it.get("external") or _yt_id(it.get("url")))]
        if vids and cfg.get("media_autoplay", True) is not False:
            QtCore.QTimer.singleShot(2200, lambda i=vids[0]: self._autoplay(i))

    def _autoplay(self, i):
        try:
            if not self.video_allowed() or getattr(self, "playing_video", False) or time.time() < self.hold_until:
                return  # لعبة تعمل، أو اخترت شيئاً بنفسك، أو تركت الصفحة
            self._muted_auto = True
            self.select(i, user=False)
            self.art.setToolTip("اضغط لتشغيل الصوت")
        except RuntimeError:
            pass

    def auto_next(self):
        try:
            if not self.isVisible() or self.underMouse() or time.time() < self.hold_until:
                return
            if getattr(self, "playing_video", False):
                return
            n = len(self.items)
            for k in range(1, n + 1):
                j = (self.cur + k) % n
                if self.items[j].get("kind") != "video":
                    break
            else:
                return
            if j == self.cur:
                return
            self.select(j, user=False)
            self.strip.ensureWidgetVisible(self.thumbs[j], 12, 0)
            # نجهّز الصورة التالية مسبقاً حتى تظهر بجودتها الكاملة فوراً
            nxt = self.items[(j + 1) % n]
            if nxt.get("full") and not nxt.get("full_local") and nxt.get("kind") != "video":
                url, ni = nxt["full"], (j + 1) % n

                def pre():
                    fp = fetch_media_file(url)
                    if fp:
                        self.main.bridge.ui.emit(lambda: self.items[ni].__setitem__("full_local", fp))
                threading.Thread(target=pre, daemon=True).start()
        except RuntimeError:
            pass

    def item_menu(self, i, pos):
        """قائمة الصورة: تعيينها خلفية أو صورة البطاقة، حفظها، حذفها من المعرض، أو إضافة صور."""
        if not self.path:
            return
        it = self.items[i] if 0 <= i < len(self.items) else None
        m = QtWidgets.QMenu(self.main)
        p, mn = self.path, self.main
        if it and it.get("kind") != "video":
            m.addAction("🖼  اجعلها صورة الخلفية في صفحة اللعبة", lambda: mn.media_set(p, it, "hero"))
            m.addAction("🃏  اجعلها صورة البطاقة في المكتبة", lambda: mn.media_set(p, it, "wide"))
            m.addAction("💾  حفظ الصورة في جهازي…", lambda: mn.media_save(it))
            m.addSeparator()
        if it and it.get("key") not in (None, "wide"):
            m.addAction("🗑  حذف من المعرض" if not it.get("user") else "🗑  حذف هذه الصورة",
                        lambda: mn.media_hide(p, it))
        m.addAction("＋  إضافة صور من جهازي…", lambda: mn.media_add(p))
        if self.n_hidden:
            m.addAction("↩  إظهار الصور المحذوفة (%d)" % self.n_hidden, lambda: mn.media_unhide(p))
        m.exec(pos)
        m.deleteLater()

    def set_thumb(self, i, path):
        try:
            self.items[i]["thumb_local"] = path
            self.thumbs[i].set_image(path)
            if i == self.cur and self.items[i].get("kind") != "video" and not self.items[i].get("full_local"):
                self.art.set_image(path)
        except (RuntimeError, IndexError):
            pass

    def set_full(self, i, path):
        try:
            self.items[i]["full_local"] = path
            if i == self.cur:
                self.art.set_image(path)
                self.push_tone()
        except (RuntimeError, IndexError):
            pass

    def push_tone(self, img=None):
        """لون المشهد الحالي إلى خلفية الصفحة (توهّج يتبع الصورة أو الفيديو)."""
        try:
            self.update()  # توهّج الحواف يتبع المشهد الجديد
            body = self.parentWidget()  # صفحة المعرض نفسه: صفحة المتجر كانت تلوّن صفحة لعبة المكتبة
            while body is not None and not isinstance(body, AmbientBody):
                body = body.parentWidget()
            if body is None:
                return
            c = image_tone(img if img is not None else self.art.pm)
            if c is not None:
                body.set_tone(c)
        except RuntimeError:
            pass

    def video_allowed(self):
        """المقطع يعمل وحده حين تراه فقط: لا أثناء لعبة تعمل أو تبدأ، ولا ونافذة البرنامج مصغّرة أو صفحته مخفية."""
        m = self.main
        return self.isVisible() and not self.window().isMinimized() and not (
            getattr(m, "running", None) or getattr(m, "ext_running", None) or getattr(m, "launching", None))

    def video_ticking(self, on):
        self._vid_ok, self._vid_held, self._last_frame = self.video_allowed(), False, None
        self.vtick.start() if on else self.vtick.stop()

    def video_step(self):
        """آخر إطار من المقطع. إشارة لكل إطار (videoFrameChanged) كانت تنتظر في صف الواجهة وتحجز ذاكرة كل إطار حين
        تتجمّد: 22 غ.ب على ماك المستخدم. السؤال عن الأخير لا يُراكم شيئاً."""
        try:
            if not getattr(self, "playing_video", False) or self.player is None:
                self.vtick.stop()
                return
            allowed = self.video_allowed()
            if allowed != self._vid_ok:  # عند التغيّر فقط: مقطع شغّلته بنفسك أثناء اللعب يبقى
                self._vid_ok = allowed
                if not allowed and not self.art.play_mark:
                    self._vid_held = True
                    self.player.pause()
                elif allowed and self._vid_held:
                    self._vid_held = False
                    self.player.play()
            f = self.sink.videoFrame()
            if f != self._last_frame:
                self._last_frame = f
                self._video_frame(f)
        except RuntimeError:
            pass

    def stop_video(self):
        try:
            self.vtick.stop()
            self._last_frame = None
            if self.player is not None:
                self.player.stop()
            if getattr(self, "player_a", None) is not None:
                self.player_a.stop()
            self.sep_audio = False
            self._yt_token = None
            self.playing_video = False
            self.art.fast = False
            self.art.progress = None
            self.art.play_mark = False
            self.art.dim = 0
        except RuntimeError:
            pass

    def step(self, d):
        if self.items:
            j = (self.cur + d) % len(self.items)
            self.select(j)
            try:
                self.strip.ensureWidgetVisible(self.thumbs[j], 12, 0)
            except (RuntimeError, IndexError):
                pass

    def select(self, i, user=True):
        if not self.items:
            self.art.set_image(None, self.name)
            return
        i = max(0, min(i, len(self.items) - 1))
        self.cur = i
        it = self.items[i]
        if getattr(self, "counter", None) is not None:
            self.counter.setText("%d / %d" % (i + 1, len(self.items)))
            self.counter.adjustSize()
        if user:  # اخترت صورة بنفسك: نوقف العرض التلقائي قليلاً لتتأملها
            self.hold_until = time.time() + 20
            self._muted_auto = False
        if it.get("kind") == "video":
            self.hold_until = float("inf")
        for j, t in enumerate(self.thumbs):
            t.ring = j == i
            t.update()
        self.stop_video()
        self.vid_caption()
        self.art.set_image(it.get("full_local") or it.get("thumb_local"), self.name)
        self.push_tone()
        if it.get("kind") == "video":
            if it.get("external") and _yt_id(it.get("url")):  # يوتيوب: داخل المعرض مثل Steam
                self.play_youtube(i, it)
            elif it.get("external"):
                self.main.video_fallback(it.get("url"), it.get("store"))
            else:
                self.play_video(it.get("url"))
        elif it.get("full") and not it.get("full_local"):
            url = it["full"]

            def job():
                fp = fetch_media_file(url)
                if fp:
                    self.main.bridge.ui.emit(lambda: self.set_full(i, fp))
            threading.Thread(target=job, daemon=True).start()

    def vid_caption(self, ms=0):
        """اسم المقطع ومدته (تُعرف حين يبدأ)، ولا شيء فوق الصور."""
        it = self.items[self.cur] if 0 <= self.cur < len(self.items) else {}
        on = it.get("kind") == "video"
        if on:
            s = int(ms / 1000)
            name = QtGui.QFontMetrics(self.vid_lbl.font()).elidedText(it.get("title") or "مقطع", Qt.TextElideMode.ElideRight, 260)
            self.vid_lbl.setText("\u200f" + name + ("، %d:%02d" % (s // 60, s % 60) if s else ""))
            self.vid_lbl.adjustSize()
            self.place_overlays()
        self.vid_lbl.setVisible(on)

    def enterEvent(self, ev):
        for w in self.nav_btns + [self.counter]:
            w.setVisible(len(self.items) > 1)
        self.strip.setVisible(self.strip_on)
        self.strip.raise_()
        self.place_overlays()

    def leaveEvent(self, ev):
        for w in self.nav_btns + [self.counter]:
            w.hide()
        self.strip.setVisible(self.strip_on and BIGMODE["on"])
        self.place_overlays()

    def place_overlays(self):
        """العدّاد أعلى الصورة، واسم المقطع أسفلها فوق صف المصغّرات إن كان ظاهراً."""
        ah = self.art.height()
        lift = self.strip.height() + 12 if not self.strip.isHidden() else 0
        self.counter.adjustSize()
        self.counter.move(14, 14)
        self.counter.raise_()
        self.vid_lbl.move(self.width() - self.vid_lbl.width() - 16, ah - self.vid_lbl.height() - 14 - lift)
        self.vid_lbl.raise_()

    def open_youtube(self):
        """مقطع يوتيوب من المعرض إن وُجد، وإلا بحث يوتيوب باسم اللعبة في المتصفح."""
        i = next((k for k, it in enumerate(self.items) if it.get("kind") == "video" and _yt_id(it.get("url"))), None)
        if i is not None:
            self.select(i)
            return
        self.main.open_url("https://www.youtube.com/results?search_query=" + urllib.parse.quote(self.name + " game"))

    def nav_dir(self, b):
        """الاختيار يتحرك في جهة السهم: المصغّرات تحته من اليمين لليسار، فالأيسر ‹ «التالي» والأيمن › «السابق»."""
        left = b.property("side") == "l" if b.property("side") else b.x() < self.width() / 2
        return 1 if left else -1

    def play_youtube(self, i, it):
        """مقطع يوتيوب في المعرض نفسه: نستخرج رابطيه المباشرين في الخلفية (ثوانٍ؛ وأول مرة تُنزَّل الأداة)."""
        import shutil
        url = it.get("url")
        first = not _ytdlp_ok(ytdlp_path()) or not (os.path.isfile(deno_path()) or shutil.which("deno")
                                                    or shutil.which("node"))
        self.main.statusBar().showMessage("⏳ تجهيز مشغّل مقاطع YouTube (مرة واحدة)…" if first
                                          else "⏳ يُجهَّز مقطع YouTube…", 8000)
        self._yt_token = tok = object()

        def job():
            st = yt_streams(url)

            def ui():
                try:
                    if getattr(self, "_yt_token", None) is not tok or self.cur != i:
                        return  # انتقلت لصورة أخرى قبل أن يجهز
                    if st:
                        self.main.statusBar().clearMessage()
                        self.play_video(st["video"], st.get("audio"))
                    else:
                        self.main.statusBar().showMessage("تعذر تشغيل مقطع YouTube هنا — فُتح في المتصفح", 8000)
                        self.main.video_fallback(url, it.get("store"))
                except RuntimeError:
                    pass
            self.main.bridge.ui.emit(ui)
        threading.Thread(target=job, daemon=True).start()

    def play_video(self, url, audio_url=None):
        """يعرض الفيديو داخل إطار الصورة نفسه (يملأ الإطار بحوافه الدائرية، بلا أشرطة سوداء).
        audio_url: صوت منفصل (يوتيوب بجودة عالية يأتي صورةً وصوتاً في رابطين) يُشغَّل متزامناً معه."""
        if not url:
            return
        try:
            from PySide6 import QtMultimedia
            if self.player is None:
                self.player = QtMultimedia.QMediaPlayer(self)
                self.audio = QtMultimedia.QAudioOutput(self)
                self.audio.setVolume(0.6)
                self.player.setAudioOutput(self.audio)
                self.sink = QtMultimedia.QVideoSink(self)
                self.player.setVideoSink(self.sink)
                self.player.positionChanged.connect(self._video_pos)
                self.player.durationChanged.connect(self.vid_caption)
                self.player.playbackStateChanged.connect(self._video_state)
                self.player.mediaStatusChanged.connect(self._video_status)
            muted = bool(getattr(self, "_muted_auto", False))
            self.audio.setMuted(muted)
            if audio_url:
                if getattr(self, "player_a", None) is None:
                    self.player_a = QtMultimedia.QMediaPlayer(self)
                    self.audio_a = QtMultimedia.QAudioOutput(self)
                    self.player_a.setAudioOutput(self.audio_a)
                self.audio_a.setVolume(self.audio.volume())
                self.audio_a.setMuted(muted)
                self.player_a.setSource(QtCore.QUrl(audio_url))
            self.sep_audio = bool(audio_url)
            self.playing_video = True
            self.art.fast = True
            self.art.progress = 0.0
            self.player.setSource(QtCore.QUrl(url))
            self.player.play()
            if self.sep_audio:
                self.player_a.play()
            self.video_ticking(True)
        except Exception:  # noqa — بدون مكتبة الفيديو: نعرض تنزيلها أو نفتح المقطع خارج البرنامج
            it = self.items[self.cur] if 0 <= self.cur < len(self.items) else {}
            self.main.video_fallback(url, it.get("store"), lambda: self.cur >= 0 and self.select(self.cur))

    def _video_frame(self, frame):
        if not getattr(self, "playing_video", False):
            return
        try:
            img = frame.toImage()
            if img.isNull():
                return
            aw, ah = self.art.width(), self.art.height()
            if aw > 0 and ah > 0 and (img.width() > aw or img.height() > ah):
                # إطار 1080p يُصغَّر مرة واحدة لحجم العرض قبل أي نسخ (كان يُنسخ ويُصغَّر ويُقنَّع بحجمه الكامل)
                img = img.scaled(aw, ah, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation)
            self.art.pm = QtGui.QPixmap.fromImage(img)
            self.art._cache = None
            self.art.update()
            now = time.time()
            if now - getattr(self, "_tone_t", 0) > 1.2:  # الخلفية تتلوّن مع مشاهد الفيديو (مرة كل ثانية تقريباً)
                self._tone_t = now
                self.push_tone(img)
        except RuntimeError:
            pass

    def _video_status(self, st):
        """انتهى المقطع: نرجع للصور ويكمل عرضها التلقائي."""
        try:
            from PySide6 import QtMultimedia
            if st != QtMultimedia.QMediaPlayer.MediaStatus.EndOfMedia or not getattr(self, "playing_video", False):
                return
            self._muted_auto = False
            self.art.setToolTip("")
            self.hold_until = 0.0
            nxt = next((j for j, it in enumerate(self.items) if it.get("kind") != "video"), None)
            if nxt is not None:
                self.select(nxt, user=False)
            else:
                self.stop_video()
        except Exception:  # noqa
            pass

    def _video_pos(self, pos):
        try:
            pa = getattr(self, "player_a", None)
            if getattr(self, "sep_audio", False) and pa is not None and pa.isSeekable() \
                    and abs(pa.position() - pos) > 250:
                pa.setPosition(pos)  # الصوت المنفصل ابتعد عن الصورة (تحميل أبطأ): نعيده لمكانها
            d = self.player.duration()
            if getattr(self, "playing_video", False) and d > 0:
                self.art.progress = pos / d
        except RuntimeError:
            pass

    def _video_state(self, st):
        try:
            from PySide6 import QtMultimedia
            paused = st == QtMultimedia.QMediaPlayer.PlaybackState.PausedState
            pa = getattr(self, "player_a", None)
            if getattr(self, "sep_audio", False) and pa is not None:
                if st == QtMultimedia.QMediaPlayer.PlaybackState.PlayingState:
                    pa.play()
                elif paused:
                    pa.pause()
            self.art.play_mark = paused and getattr(self, "playing_video", False)
            self.art.dim = 60 if self.art.play_mark else 0
            self.art.update()
        except Exception:  # noqa
            pass

    def toggle_video(self):
        # الفحص قبل الاستيراد: بلا مكتبة الفيديو (PySide6 بلا QtMultimedia كما في بعض أجهزة ستيم دك)
        # لا يُنشأ مشغّل أصلاً، وكانت كل ضغطة على الصورة ترمي ImportError (Sentry GAME-ARABIZER-APP-3)
        if self.player is None or not getattr(self, "playing_video", False):
            return False
        from PySide6 import QtMultimedia
        if getattr(self, "_muted_auto", False):  # بدأ وحده بلا صوت: الضغطة الأولى تشغّل الصوت
            self._muted_auto = False
            self.hold_until = float("inf")
            self.art.setToolTip("")
            self.audio.setMuted(False)
            if getattr(self, "audio_a", None) is not None:
                self.audio_a.setMuted(False)
            return True
        if self.player.playbackState() == QtMultimedia.QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()
        return True

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        w = self.width()
        ah = min(self.max_h, int(w * 9 / 16))
        k = 5 if w >= 420 else 4
        tw = min(132, (w - 32 - (k - 1) * 10) // k)  # مصغّرات صغيرة داخل الصورة، والبقية بالتمرير
        th = int(tw * 10 / 16)
        if self.minimumHeight() != ah or self.maximumHeight() != ah:
            self.setFixedHeight(ah)
        for t in self.thumbs + self.tile_btns:
            t.setFixedSize(tw, th)
        self.art.setGeometry(0, 0, w, ah)
        self.strip.setGeometry(16, ah - th - 16, w - 32, th)
        self.strip.raise_()
        for b, x in zip(self.nav_btns, (w - 46, 12) if self.isRightToLeft() else (12, w - 46)):
            b.move(int(x), int((ah - 34) / 2))
            b.raise_()
            side = "l" if x < w / 2 else "r"  # كل سهم يشير لجهة طرفه: الأيسر ‹ والأيمن ›
            if b.property("side") != side:
                b.setProperty("side", side)
                b.setIcon(make_icon("chev_" + side, "#FFFFFF", 18))
        self.place_overlays()

    def set_max_h(self, h):
        """أقصى ارتفاع للمعرض، ليبقى ما تحته ظاهراً في النافذة القصيرة."""
        if h != self.max_h:
            self.max_h = h
            self.setFixedHeight(min(h, int(self.width() * 9 / 16)))

    def wheelEvent(self, e):
        e.ignore()


