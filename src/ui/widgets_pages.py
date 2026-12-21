# @arabizer-part indent=4
class Onboarding(QtWidgets.QWidget):
    """ترحيب أول مرة: ثلاث شاشات قصيرة بنقاط تقدم وانتقال ناعم، فوق البرنامج بخلفية معتمة."""
    STEPS = [("ع", "أهلاً في معرّب الألعاب",
              "يعرّب ألعابك بضغطة: يترجم النصوص ويضبط الخط العربي واتجاه الكتابة، ويحفظ كل شيء لتعيده متى شئت."),
             ("+", "أضف ألعابك",
              "اسحب مجلد اللعبة إلى النافذة، أو اضغط «إضافة لعبة»، أو اربط Steam وF95zone وitch.io فتظهر ألعابك تلقائياً."),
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
        self.title = QtWidgets.QLabel()
        self.title.setObjectName("onbTitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(self.title)
        self.body = QtWidgets.QLabel()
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
        an.setDuration(320)
        an.setStartValue(0.0)
        an.setEndValue(1.0)
        an.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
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
        an.setDuration(220)
        an.setStartValue(1.0)
        an.setEndValue(0.0)
        an.finished.connect(lambda: (self.hide(), self.deleteLater(), self.done_cb()))
        an.start(QtCore.QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

    def resizeEvent(self, e):
        super().resizeEvent(e)


class OpsDialog(QtWidgets.QDialog):
    """لوحة العمليات: التعريب الجاري، قائمة الانتظار، والتحسين بالذكاء الاصطناعي — إيقاف واستئناف وترتيب."""
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.setWindowTitle("العمليات وقائمة الانتظار")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setMinimumSize(620, 560)
        v = QtWidgets.QVBoxLayout(self)
        v.setSpacing(10)

        v.addWidget(label("🌐 التعريب", "h2"))
        self.job_lbl = label("", "muted", True)
        v.addWidget(self.job_lbl)
        jr = QtWidgets.QHBoxLayout()
        self.b_jpause = button("⏸ إيقاف مؤقت", None, lambda: (main.job_pause(), self.refresh()))
        self.b_jstop = button("⏹ إيقاف", "danger", lambda: (main.cancel(), self.refresh()))
        jr.addWidget(self.b_jpause)
        jr.addWidget(self.b_jstop)
        jr.addStretch(1)
        v.addLayout(jr)
        v.addWidget(label("قائمة الانتظار (تبدأ تلقائياً واحدة بعد الأخرى):", "muted"))
        self.jlist = QtWidgets.QListWidget()
        self.jlist.setMinimumHeight(120)
        v.addWidget(self.jlist)
        qr = QtWidgets.QHBoxLayout()
        for txt, fn in (("▶ ابدأ / استئناف", self.j_resume), ("⏸ إيقاف مؤقت", self.j_pause),
                        ("⬆", lambda: self.j_move(-1)), ("⬇", lambda: self.j_move(1)), ("✕ إزالة", self.j_remove)):
            qr.addWidget(button(txt, None, fn))
        qr.addStretch(1)
        qr.addWidget(button("➕ إضافة ألعاب…", None, self.j_add))
        v.addLayout(qr)

        v.addSpacing(8)
        v.addWidget(label("✨ تحسين الترجمة بالذكاء الاصطناعي (في الخلفية)", "h2"))
        self.ref_lbl = label("", "muted", True)
        v.addWidget(self.ref_lbl)
        rr = QtWidgets.QHBoxLayout()
        self.b_rpause = button("⏸ إيقاف مؤقت", None, lambda: (main.refine_pause_current(), self.refresh()))
        self.hold = QtWidgets.QCheckBox("إيقاف التحسين في الخلفية كلياً حتى أشغّله")
        self.hold.toggled.connect(lambda on: main.refine_set_hold(on))
        rr.addWidget(self.b_rpause)
        rr.addWidget(self.hold)
        rr.addStretch(1)
        v.addLayout(rr)
        self.rlist = QtWidgets.QListWidget()
        self.rlist.setMinimumHeight(110)
        v.addWidget(self.rlist)
        r2 = QtWidgets.QHBoxLayout()
        for txt, fn in (("▶ استئناف", self.r_resume), ("⏸ إيقاف مؤقت", self.r_pause),
                        ("⬆", lambda: self.r_move(-1)), ("⬇", lambda: self.r_move(1)), ("✕ إزالة", self.r_remove)):
            r2.addWidget(button(txt, None, fn))
        r2.addStretch(1)
        v.addLayout(r2)

        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)
        self.refresh()

    # ---- عرض ----
    def _name(self, p):
        return (lib_get(p) or {}).get("name") or game_name(p)

    def _fill(self, lw, items, fmt):
        cur = lw.currentItem().data(Qt.ItemDataRole.UserRole) if lw.currentItem() else None
        lw.blockSignals(True)
        lw.clear()
        for i, p in enumerate(items):
            it = QtWidgets.QListWidgetItem(fmt(i, p))
            it.setData(Qt.ItemDataRole.UserRole, p)
            lw.addItem(it)
            if p == cur:
                lw.setCurrentItem(it)
        lw.blockSignals(False)

    def refresh(self):
        m = self.main
        if m.busy and getattr(m, "job_root", None):
            d, n = getattr(m, "job_prog", (0, 0))
            st = STAGES[min(getattr(m, "job_stage", 0), len(STAGES) - 1)]
            self.job_lbl.setText("⏳ يعمل الآن: %s — %s%s" % (self._name(m.job_root), st,
                                                              ("  (%d / %d)" % (d, n)) if n else ""))
        elif getattr(m, "batch", None):
            self.job_lbl.setText("⏳ «تحديث الكل» يعمل")
        else:
            self.job_lbl.setText("لا يوجد تعريب يعمل الآن.")
        self.b_jpause.setEnabled(bool(m.busy))
        self.b_jstop.setEnabled(bool(m.busy))
        batch = list(getattr(m, "batch", None) or [])
        self._fill(self.jlist, m.jq + [b for b in batch if b not in m.jq],
                   lambda i, p: "%d. %s%s" % (i + 1, self._name(p),
                                              "   ⏸ موقوفة" if p in m.jq_paused else
                                              ("   (تحديث الكل)" if p in batch else "   ⌛ في الانتظار")))
        if m.refine_root and m.refine_info:
            _, nm, how, d, n = m.refine_info
            self.ref_lbl.setText("✨ يعمل الآن: %s %s — %d / %d" % (nm, how, d, n))
        elif m.refine_hold:
            self.ref_lbl.setText("⏸ التحسين في الخلفية موقوف.")
        else:
            self.ref_lbl.setText("لا يوجد تحسين يعمل الآن." + (" (ينتظر انتهاء التعريب)" if m.busy and m.refine_queue else ""))
        self.b_rpause.setEnabled(bool(m.refine_root))
        self.hold.blockSignals(True)
        self.hold.setChecked(bool(m.refine_hold))
        self.hold.blockSignals(False)
        self._fill(self.rlist, list(m.refine_queue),
                   lambda i, p: "%d. %s%s" % (i + 1, self._name(p),
                                              "   ⏸ موقوفة" if p in m.refine_paused else "   ⌛ في الانتظار"))

    # ---- قائمة التعريب ----
    def _sel(self, lw):
        it = lw.currentItem()
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def j_resume(self):
        m, p = self.main, self._sel(self.jlist)
        if not p:
            QtCore.QTimer.singleShot(0, m.jq_next)
            return
        m.jq_paused.discard(p)
        if p not in m.jq:
            m.jq.append(p)
        if not m.busy and not getattr(m, "batch", None):
            m.jq.remove(p)
            m.jq.insert(0, p)
            m.jq_next()
        self.refresh()

    def j_pause(self):
        p = self._sel(self.jlist)
        if p:
            self.main.jq_paused.add(p)
            if p not in self.main.jq:
                self.main.jq.append(p)
                b = getattr(self.main, "batch", None)
                if b and p in b:
                    b.remove(p)
        self.refresh()

    def j_move(self, d):
        m, p = self.main, self._sel(self.jlist)
        if p in m.jq:
            i = m.jq.index(p)
            j = max(0, min(len(m.jq) - 1, i + d))
            m.jq.insert(j, m.jq.pop(i))
        self.refresh()

    def j_remove(self):
        m, p = self.main, self._sel(self.jlist)
        if p in m.jq:
            m.jq.remove(p)
        m.jq_paused.discard(p)
        b = getattr(m, "batch", None)
        if b and p in b:
            b.remove(p)
        self.refresh()

    def j_add(self):
        m = self.main
        menu = QtWidgets.QMenu(self)
        for e in sorted(lib_load(), key=lambda e: (e.get("name") or "").lower()):
            p = e.get("path")
            if not p or p in m.jq or p == getattr(m, "job_root", None):
                continue
            menu.addAction(e.get("name") or game_name(p), lambda *_, p=p: (m.start_job(p) if m.busy else
                                                                           (m.jq.append(p), m.jq_next()),
                                                                           self.refresh()))
        menu.exec(QtGui.QCursor.pos())

    # ---- قائمة التحسين ----
    def r_resume(self):
        m, p = self.main, self._sel(self.rlist)
        if m.refine_hold:
            m.refine_set_hold(False)
        if p:
            m.refine_paused.discard(p)
            if p in m.refine_queue:
                m.refine_queue.remove(p)
                m.refine_queue.insert(0, p)
        else:
            m.refine_paused.clear()
        m.resume_refines()
        self.refresh()

    def r_pause(self):
        m, p = self.main, self._sel(self.rlist)
        if p:
            m.refine_paused.add(p)
        self.refresh()

    def r_move(self, d):
        m, p = self.main, self._sel(self.rlist)
        if p in m.refine_queue:
            i = m.refine_queue.index(p)
            j = max(0, min(len(m.refine_queue) - 1, i + d))
            m.refine_queue.insert(j, m.refine_queue.pop(i))
        self.refresh()

    def r_remove(self):
        m, p = self.main, self._sel(self.rlist)
        if p in m.refine_queue:
            m.refine_queue.remove(p)
            m.refine_paused.add(p)  # لا تعود تلقائياً في هذه الجلسة
        self.refresh()

class WideArt(QtWidgets.QFrame):
    """صورة عريضة بحواف دائرية تملأ مساحتها (بطاقات المكتبة ومعرض صفحة اللعبة)."""
    def __init__(self, radius=18):
        super().__init__()
        self.radius = radius
        self.pm = None
        self.name = ""
        self.hue = 220
        self.hover = False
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
        an.setDuration(380)
        an.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)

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
            self._zanim.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
            self._zanim.valueChanged.connect(self._zstep)
        self._zanim.stop()
        self._zanim.setDuration(180)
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

    def _edge_mask(self, w, h, frac=0.09):
        """قناع شفافية: الوسط معتم والحواف تتلاشى (يُحفظ لكل حجم)."""
        key = (w, h, frac)
        m = getattr(self, "_mask", None)
        if m is not None and m[0] == key:
            return m[1]
        img = QtGui.QImage(w, h, QtGui.QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        q = QtGui.QPainter(img)
        f = max(18.0, min(w, h) * frac)
        gx = QtGui.QLinearGradient(0, 0, w, 0)
        gx.setColorAt(0, QtGui.QColor(0, 0, 0, 0))
        gx.setColorAt(f / w, QtGui.QColor(0, 0, 0, 255))
        gx.setColorAt(1 - f / w, QtGui.QColor(0, 0, 0, 255))
        gx.setColorAt(1, QtGui.QColor(0, 0, 0, 0))
        q.fillRect(0, 0, w, h, gx)
        q.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_DestinationIn)
        gy = QtGui.QLinearGradient(0, 0, 0, h)
        gy.setColorAt(0, QtGui.QColor(0, 0, 0, 0))
        gy.setColorAt(f / h, QtGui.QColor(0, 0, 0, 255))
        gy.setColorAt(1 - f * 1.3 / h, QtGui.QColor(0, 0, 0, 255))
        gy.setColorAt(1, QtGui.QColor(0, 0, 0, 0))
        q.fillRect(0, 0, w, h, gy)
        q.end()
        self._mask = (key, img)
        return img

    def _feathered(self, s, src):
        """الصورة بالحجم المعروض بعد تطبيق قناع الحواف."""
        w, h = max(1, self.width()), max(1, self.height())
        img = QtGui.QImage(w, h, QtGui.QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        q = QtGui.QPainter(img)
        q.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        q.drawPixmap(QtCore.QRectF(0, 0, w, h), s, src)
        q.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_DestinationIn)
        q.drawImage(0, 0, self._edge_mask(w, h))
        q.end()
        return img

    def _feathered_fit(self, s):
        """المعرض: الصورة كاملة (بلا قص) وحوافها تذوب بعرض واسع في خلفية الصفحة (مثل GameHub)."""
        w, h = max(1, s.width()), max(1, s.height())
        img = QtGui.QImage(w, h, QtGui.QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        q = QtGui.QPainter(img)
        q.drawPixmap(0, 0, s)
        q.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_DestinationIn)
        q.drawImage(0, 0, self._edge_mask(w, h, 0.17))
        q.end()
        return img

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
        if gp and self.zoom > 0.01:  # ظل خفيف تحت البطاقة المرفوعة
            p.setPen(Qt.PenStyle.NoPen)
            for k in range(3):
                p.setBrush(QtGui.QColor(0, 0, 0, int(28 * self.zoom)))
                p.drawRoundedRect(r.adjusted(-k - 1, -k + 1, k + 1, k + 3), self.radius + k, self.radius + k)
        clip = QtGui.QPainterPath()
        clip.addRoundedRect(r, self.radius, self.radius)
        p.setClipPath(clip)
        if self.pm is not None and getattr(self, "feather", False):
            key = (self.width(), self.height(), "fit")
            if not self._cache or self._cache[0] != key:
                mode = Qt.TransformationMode.FastTransformation if getattr(self, "fast", False) \
                    else Qt.TransformationMode.SmoothTransformation
                pm_ = self.pm
                if pm_.size() != pm_.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio):
                    pm_ = pm_.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio, mode)
                # الحواف الذائبة تُحسب مرة لكل صورة أو إطار فيديو، لا مع كل إعادة رسم للصفحة
                # (توهّج الخلفية يعيد رسم الصفحة 60 مرة في الثانية أثناء انتقال لونه)
                self._cache = (key, pm_, self._feathered_fit(pm_))
            s, fimg = self._cache[1], self._cache[2]
            tr = QtCore.QRectF((self.width() - s.width()) / 2, (self.height() - s.height()) / 2, s.width(), s.height())
            p.setClipping(False)  # لا إطار مدوّر: الحواف نفسها تذوب
            p.setOpacity(self._fade)
            p.drawImage(tr, fimg)
            p.setOpacity(1.0)
            p.setClipPath(clip)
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
            if getattr(self, "feather", False):  # المعرض: حواف تذوب في توهّج ألوان المشهد (مثل GameHub)
                p.setOpacity(self._fade)
                p.drawImage(r, self._feathered(s, src))
                p.setOpacity(1.0)
            else:
                if self._fade < 0.999:
                    p.fillRect(r, QtGui.QColor(colors.get("panel2", "#24272E")))
                    p.setOpacity(self._fade)
                p.drawPixmap(r, s, src)
                p.setOpacity(1.0)
        elif time.time() < self.skeleton_until:  # هيكل متلألئ حتى تصل الصورة
            base = QtGui.QColor(colors.get("panel2", "#24272E"))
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
            f.setPointSize(max(11, min(22, self.height() // 9)))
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
                       QtGui.QColor(colors.get("accent", "#D7B46A")))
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
        ic.setPixmap(make_icon("search", "#C9CDD6", 24).pixmap(24, 24))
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
                b.setIcon(make_icon(btn_icon, "#C9CDD6", 18))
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
    """شبكة بطاقات عريضة: عدد الأعمدة وعرض البطاقة يتبعان عرض النافذة فتملأ السطر كاملاً."""
    MINW, MAXW, GAP = 150, 340, 20

    def __init__(self):
        super().__init__()
        self.lay = QtWidgets.QGridLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setHorizontalSpacing(self.GAP)
        self.lay.setVerticalSpacing(24)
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
        try:
            avail = int(avail)
        except (TypeError, ValueError):
            avail = 0
        if avail > 50:
            # مثل GameHub: 4 أعمدة ثابتة في الأحجام المعتادة، والبطاقات تكبر مع النافذة
            if BIGMODE["on"]:  # الشاشة الكبيرة: بطاقات أكبر (3 أعمدة على 1280×800)
                cols = 2 if avail < 700 else 3 if avail < 1300 else 4 if avail < 1800 else 5
                tw = min(460, max(160, (avail - self.GAP * (cols - 1)) // cols))
            else:
                cols = 2 if avail < 360 else 3 if avail < 500 else 4 if avail < 1150 else 5 if avail < 1450 else 6
                tw = min(self.MAXW, max(120, (avail - self.GAP * (cols - 1)) // cols))
        else:
            cols, tw = 3, self.MINW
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

def status_badge(it):
    """علامة صغيرة بجانب اسم اللعبة: ✓ معرّبة، نسبة، تعريب حي، أو لا شيء."""
    st, tone = game_status(it)
    lb = QtWidgets.QLabel()
    lb.setObjectName("badgeIcon")
    if tone == "ok":
        lb.setPixmap(make_icon("check", colors.get("accent", "#D7B46A"), 22).pixmap(22, 22))
        lb.setToolTip("معرّبة بالكامل")
    elif tone == "warn":
        lb.setText(st)
        lb.setObjectName("pctBadge")
        lb.setToolTip("نسبة النصوص المعرّبة")
    elif tone == "info":
        lb.setPixmap(make_icon("bolt", colors.get("info", "#B9C2FF"), 20).pixmap(20, 20))
        lb.setToolTip(st)
    elif tone == "bad":
        lb.setText("⚠")
        lb.setToolTip(st)
    elif tone == "plain":  # لم تُعرّب: هل يدعم البرنامج محركها، أم ترجمة الشاشة هي الطريق؟
        if (it.get("engine") or "custom") not in ("custom", "unknown", ""):
            lb.setPixmap(make_icon("translate", colors.get("muted", "#9197A3"), 20).pixmap(20, 20))
            lb.setToolTip("قابلة للتعريب (%s) — افتحها واضغط «تعريب الآن»" % ((it.get("label") or "").split(" (")[0]
                                                                          or it.get("engine")))
        else:
            lb.setPixmap(make_icon("monitor", colors.get("muted", "#9197A3"), 20).pixmap(20, 20))
            lb.setToolTip("محركها غير مدعوم بعد — ترجمة الشاشة تعمل معها")
    return lb


def game_store_kind(it):
    """منصة اللعبة لشعار الغلاف: steam / itch / gog / epic، أو None."""
    src = str(it.get("source") or "").lower()
    p = str(it.get("path") or "").lower().replace("\\", "/")
    if it.get("appid") or "steamapps" in p:
        return "steam"
    for k, keys in (("itch", ("itch",)), ("gog", ("gog",)), ("epic", ("epic", "legendary"))):
        if any(x in src for x in keys) or any(("/%s" % x) in p for x in keys):
            return k
    return None

class Tile(QtWidgets.QFrame):
    """بطاقة لعبة عريضة: الصورة ثم الاسم وحالة التعريب. ضغطة تفتح صفحتها، والزر الأيمن يفتح القائمة."""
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
        v.setSpacing(9)
        self.art = WideArt(14)
        v.addWidget(self.art)
        row = QtWidgets.QHBoxLayout()
        row.setContentsMargins(2, 0, 2, 0)
        row.setSpacing(8)
        self.nm = QtWidgets.QLabel()
        self.nm.setObjectName("cardName")
        self.nm.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.nm, 1)
        self.badge = status_badge(it)
        row.addWidget(self.badge)
        v.addLayout(row)
        sk = game_store_kind(it)
        self.store_mark = None
        if sk:  # شعار المنصة في زاوية الغلاف (مثل بطاقات GameHub)
            m_ = QtWidgets.QLabel(self.art)
            m_.setObjectName("storeMark")
            m_.setFixedSize(30, 30)
            m_.setAlignment(Qt.AlignmentFlag.AlignCenter)
            m_.setPixmap(brand_icon(sk, "#FFFFFF", 16).pixmap(16, 16))
            m_.setToolTip({"steam": "Steam", "itch": "itch.io", "gog": "GOG", "epic": "Epic Games"}[sk])
            self.store_mark = m_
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
        self.set_width(TileGrid.MINW)
        c0 = find_wide(it, allow_net=False)
        if not c0 and time.time() - (it.get("wide_tried2") or 0) > 86400:
            self.art.start_skeleton()  # الصورة في الطريق: هيكل متلألئ بدل الفراغ
        self.set_cover(c0)
        self.set_running(self.path in self.main.running)

    def set_width(self, w):
        h = int(w * 0.575)
        self.art.setFixedSize(w, h)
        self.art.grow_pad = max(4, int(w * 0.025))  # مساحة يكبر فيها الإطار عند التمرير
        self.setFixedSize(w, h + 34)
        if getattr(self, "nver_pill", None) is not None:
            self.nver_pill.move(w - self.nver_pill.width() - 12, 12)
        if getattr(self, "store_mark", None) is not None:
            self.store_mark.move(w - 40, h - 40)
        self.nm.ensurePolished()  # خط الاسم من الأنماط (أعرض): بدونه يُقصّ بعرض خط أصغر فيُقطع أول الاسم
        fm = self.nm.fontMetrics()
        bw = self.badge.sizeHint().width() if (self.badge.text() or not self.badge.pixmap().isNull()) else 0
        nm = self.it.get("_display") or self.it.get("name", "?")
        if self.it.get("_parts", 1) > 1:
            nm = "%s  ·  %d أجزاء" % (nm, self.it["_parts"])
        self.nm.setText(fm.elidedText(nm, Qt.TextElideMode.ElideRight, w - bw - 16))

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
            self._an.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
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

    def paintEvent(self, ev):
        if self.color is None or cfg.get("theme", "dark") == "light":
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
    """معرض صفحة اللعبة: صورة كبيرة، مصغّرات للصور والمقاطع، وشريط التشغيل العائم أسفلها."""
    def __init__(self, main, items, name, bar, path=None):
        super().__init__()
        self.main, self.name, self.items, self.path = main, name, list(items), path
        self.n_hidden = 0
        self.cur = -1
        self.player = self.video = self.audio = None
        self.art = WideArt(26)
        self.art.feather = True  # الحواف تذوب في توهّج المشهد (paintEvent أدناه)
        self.art.setParent(self)
        self.art.setCursor(Qt.CursorShape.PointingHandCursor)
        self.art.mousePressEvent = lambda e: self.toggle_video()  # ضغطة على الفيديو: إيقاف مؤقت / استئناف
        self.strip = QtWidgets.QScrollArea(self)
        self.strip.setObjectName("thumbStrip")
        self.strip.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self.strip.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.strip.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.strip.setWidgetResizable(True)
        # أثناء الفيديو يختفي شريط الصور بنعومة، ويظهر إذا اقتربت الفأرة منه (مثل GameHub)
        self.strip_fx = QtWidgets.QGraphicsOpacityEffect(self.strip)
        self.strip_fx.setOpacity(1.0)
        self.strip.setGraphicsEffect(self.strip_fx)
        self.strip_anim = QtCore.QPropertyAnimation(self.strip_fx, b"opacity", self)
        self.strip_anim.setDuration(220)
        self.strip_shown = True
        self.strip_fixed = True  # عمود مستقل بجانب الصورة (لا يغطيها): يبقى ظاهراً دائماً
        # الصور أيضاً: بعد ثوانٍ بلا حركة قرب الشريط يختفي، ويعود عند اقتراب الفأرة
        self.strip_idle = QtCore.QTimer(self)
        self.strip_idle.setSingleShot(True)
        self.strip_idle.setInterval(3500)
        self.strip_idle.timeout.connect(self._strip_idle_hide)
        QtCore.QTimer.singleShot(0, self.strip_idle.start)
        self.setMouseTracking(True)
        self.art.setMouseTracking(True)
        self.art.installEventFilter(self)
        self.strip.viewport().installEventFilter(self)
        holder = QtWidgets.QWidget()
        holder.setObjectName("thumbHolder")
        self.tl = QtWidgets.QVBoxLayout(holder)
        self.tl.setContentsMargins(0, 0, 0, 0)
        self.tl.setSpacing(12)
        self.thumbs = []
        for i, it in enumerate(self.items):
            t = WideArt(12)
            t.setCursor(Qt.CursorShape.PointingHandCursor)
            t.set_image(it.get("thumb_local"), name)
            t.play_mark = it.get("kind") == "video"
            t.setToolTip("مقطع: " + (it.get("title") or "") if t.play_mark else "")
            t.mousePressEvent = lambda e, i=i: (self.select(i) if e.button() == Qt.MouseButton.LeftButton else None)
            t.contextMenuEvent = lambda e, i=i: self.item_menu(i, e.globalPos())
            self.tl.addWidget(t)
            self.thumbs.append(t)
        self.add_btn = None
        if path:
            self.add_btn = QtWidgets.QPushButton("＋  إضافة صور")
            self.add_btn.setObjectName("addThumb")
            self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.add_btn.setToolTip("أضف صوراً من جهازك إلى معرض هذه اللعبة")
            self.add_btn.clicked.connect(lambda *_: self.main.media_add(self.path))
            self.tl.addWidget(self.add_btn)
        self.tl.addStretch(1)
        self.strip.setWidget(holder)
        self.strip.setVisible(len(self.items) > 1 or bool(path))
        self.art.contextMenuEvent = lambda e: self.item_menu(self.cur, e.globalPos())
        self.bar = bar
        bar.setParent(self)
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
            b.setVisible(len(self.items) > 1)
            self.nav_btns.append(b)
        self.counter = QtWidgets.QLabel(self)
        self.counter.setObjectName("galCount")
        self.counter.setStyleSheet("QLabel#galCount{background:rgba(0,0,0,0.38);color:white;border-radius:9px;"
                                   "padding:1px 8px;font-size:11px;}")
        self.counter.setVisible(len(self.items) > 1)
        self.hold_until = 0.0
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
            if not self.isVisible() or getattr(self, "playing_video", False) or time.time() < self.hold_until:
                return  # اخترت شيئاً بنفسك، أو تركت الصفحة
            self._muted_auto = True
            self.select(i, user=False)
            self.art.setToolTip("اضغط لتشغيل الصوت")
        except RuntimeError:
            pass

    def auto_next(self):
        try:
            if not self.isVisible() or self.underMouse() or time.time() < self.hold_until:
                return
            if self._near_strip(self.mapFromGlobal(QtGui.QCursor.pos())):
                return  # الفأرة قرب المصغّرات: لا نحرّكها تحتها فتضغط صورة غير التي قصدتها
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
            self.strip.ensureWidgetVisible(self.thumbs[j], 0, 12)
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
            body = getattr(self.main, "game_body", None)
            if body is None or not hasattr(body, "set_tone"):
                return
            c = image_tone(img if img is not None else self.art.pm)
            if c is not None:
                body.set_tone(c)
        except RuntimeError:
            pass

    def stop_video(self):
        try:
            if self.player is not None:
                self.player.stop()
            if getattr(self, "player_a", None) is not None:
                self.player_a.stop()
            self.sep_audio = False
            self._yt_token = None
            was = getattr(self, "playing_video", False)
            self.playing_video = False
            if was:  # انتهى الفيديو: يعود الشريط، ثم يختفي بعد مهلة كالصور
                self.show_strip(True)
                self.strip_idle.start()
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
                self.strip.ensureWidgetVisible(self.thumbs[j], 0, 12)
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
            t.hover = j == i
            t.dim = 0 if j == i else 80
            t.update()
        self.stop_video()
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

    def show_strip(self, on):
        if not on and getattr(self, "strip_fixed", False):
            return
        if on == self.strip_shown:
            return
        self.strip_shown = on
        self.strip_anim.stop()
        self.strip_anim.setStartValue(self.strip_fx.opacity())
        self.strip_anim.setEndValue(1.0 if on else 0.0)
        self.strip_anim.start()
        self.strip.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, not on)

    def _strip_idle_hide(self):
        try:
            if self.strip.underMouse() or self._near_strip(self.mapFromGlobal(QtGui.QCursor.pos())):
                self.strip_idle.start()  # الفأرة عنده: نؤجل
                return
            self.show_strip(False)
        except RuntimeError:
            pass

    def _near_strip(self, pos):
        g = self.strip.geometry().adjusted(-90, -30, 90, 30)
        return g.contains(pos)

    def eventFilter(self, obj, ev):
        try:
            t = ev.type()
            video = getattr(self, "playing_video", False)
            if t == QtCore.QEvent.Type.MouseMove:
                pos = obj.mapTo(self, ev.position().toPoint())
                if self._near_strip(pos):
                    self.show_strip(True)
                    self.strip_idle.stop()
                elif video:
                    self.show_strip(False)
                elif self.strip_shown and not self.strip_idle.isActive():
                    self.strip_idle.start()
            elif t == QtCore.QEvent.Type.Enter and obj is self.strip.viewport():
                self.show_strip(True)
                self.strip_idle.stop()
            elif t == QtCore.QEvent.Type.Leave:
                if video and obj is self.art:
                    QtCore.QTimer.singleShot(150, lambda: getattr(self, "playing_video", False)
                                             and not self.strip.underMouse() and self.show_strip(False))
                else:
                    self.strip_idle.start()
        except RuntimeError:
            pass
        return False

    def nav_dir(self, b):
        """السهم الأيسر ‹ «السابق» والأيمن › «التالي» (اختيار المستخدم، كما يشير كل سهم)."""
        left = b.property("side") == "l" if b.property("side") else b.x() < self.width() / 2
        return -1 if left else 1

    def play_youtube(self, i, it):
        """مقطع يوتيوب في المعرض نفسه: نستخرج رابطيه المباشرين في الخلفية (ثوانٍ؛ وأول مرة تُنزَّل الأداة)."""
        import shutil
        url = it.get("url")
        first = not _ytdlp_ok(ytdlp_path()) or not (os.path.isfile(deno_path()) or shutil.which("deno")
                                                    or shutil.which("node"))
        self.main.statusBar().showMessage("⏳ تجهيز مشغّل مقاطع يوتيوب (مرة واحدة)…" if first
                                          else "⏳ يُجهَّز مقطع يوتيوب…", 8000)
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
                        self.main.statusBar().showMessage("تعذّر تشغيل مقطع يوتيوب هنا — فُتح في المتصفح", 8000)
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
                self.sink.videoFrameChanged.connect(self._video_frame)
                self.player.positionChanged.connect(self._video_pos)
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
            QtCore.QTimer.singleShot(1200, lambda: getattr(self, "playing_video", False)
                                     and not self._near_strip(self.mapFromGlobal(QtGui.QCursor.pos()))
                                     and self.show_strip(False))
            self.art.fast = True
            self.art.progress = 0.0
            self.player.setSource(QtCore.QUrl(url))
            self.player.play()
            if self.sep_audio:
                self.player_a.play()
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
        # عمود المصغّرات مستقل بجانب الصورة، والصورة كاملة بلا قص، وشريط الأزرار تحتها (لا يغطيها)
        w = self.width()
        ah = max(240, min(520, int(w * 0.46)))
        bh = self.bar.sizeHint().height()
        want = ah + bh + 18
        if self.minimumHeight() != want or self.maximumHeight() != want:
            self.setMinimumHeight(want)
            self.setMaximumHeight(want)
        side = not self.strip.isHidden()
        tw = max(110, min(170, int(w * 0.14))) if side else 0
        th = int(tw * 0.5625)
        for t in self.thumbs:
            t.setFixedSize(tw, th)
        if self.add_btn is not None:
            self.add_btn.setFixedSize(tw, max(40, th // 2))
        gap = 16 if side else 0
        rtl = self.isRightToLeft()
        ax = 0 if rtl else tw + gap
        aw = w - tw - gap
        self.art.setGeometry(ax, 0, aw, ah)
        if side:
            self.strip.setGeometry(w - tw if rtl else 0, 0, tw, ah)
            self.strip.raise_()
        for b, x in zip(self.nav_btns, (ax + aw - 46, ax + 12) if rtl else (ax + 12, ax + aw - 46)):
            b.move(int(x), int((ah - 34) / 2))
            b.raise_()
            side = "l" if x < ax + aw / 2 else "r"  # كل سهم يشير لجهة طرفه: الأيسر ‹ والأيمن ›
            if b.property("side") != side:
                b.setProperty("side", side)
                b.setIcon(make_icon("chev_" + side, "#FFFFFF", 18))
        self.counter.adjustSize()
        self.counter.move(int(ax + (aw - self.counter.width()) / 2), ah - self.counter.height() - 10)
        self.counter.raise_()
        bw = self.bar.sizeHint().width()
        self.bar.setGeometry(int(ax + (aw - bw) / 2), ah + 12, bw, bh)
        self.bar.raise_()

    def paintEvent(self, ev):
        """لا صندوق خلف الصورة: حوافها تذوب في خلفية الصفحة (المتلوّنة بلون المشهد عبر set_tone)."""
        pm = self.art.pm
        if pm is None or getattr(self.art, "feather", False):
            return
        try:
            k = pm.cacheKey()
            if getattr(self, "_glow_key", None) != k:
                small = pm.scaled(24, 14, Qt.AspectRatioMode.IgnoreAspectRatio,
                                  Qt.TransformationMode.SmoothTransformation)
                self._glow = small.scaled(96, 56, Qt.AspectRatioMode.IgnoreAspectRatio,
                                          Qt.TransformationMode.SmoothTransformation)
                self._glow_key = k
            p = QtGui.QPainter(self)
            p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
            p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
            r = QtCore.QRectF(self.art.geometry())
            path = QtGui.QPainterPath()
            path.addRoundedRect(r, 26, 26)
            p.setClipPath(path)
            p.setOpacity(0.9)
            p.drawPixmap(r, self._glow, QtCore.QRectF(self._glow.rect()))
            p.end()
        except RuntimeError:
            pass

    def relayout_bar(self):
        """زر التشغيل تغيّر نصه (تشغيل / جاري التشغيل / إنهاء اللعبة): نعيد قياس الشريط حتى لا يُقص النص."""
        try:
            self.bar.adjustSize()
            ag = self.art.geometry()
            bw, bh = self.bar.sizeHint().width(), self.bar.sizeHint().height()
            self.bar.setGeometry(int(ag.x() + (ag.width() - bw) / 2), ag.height() + 12, bw, bh)
            self.bar.raise_()
        except RuntimeError:
            pass

    def wheelEvent(self, e):
        e.ignore()

def external_game_pids(root):
    """عمليات لعبة ويندوز شغّلها GameHub أو Steam (نعرفها من اسم ملف التشغيل exe في سطر الأوامر)."""
    import subprocess
    try:
        exes = [n for n in os.listdir(root) if n.lower().endswith(".exe") and not SKIP_EXE.search(n)]
    except OSError:
        return []
    pids = []
    for n in exes:
        try:
            out = subprocess.run(["pgrep", "-f", re.escape(n)], capture_output=True, text=True, timeout=5).stdout
            pids += [int(x) for x in out.split() if x.strip().isdigit() and int(x) != os.getpid()]
        except Exception:  # noqa
            pass
    return sorted(set(pids))

