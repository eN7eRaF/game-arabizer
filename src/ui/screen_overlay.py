# @arabizer-part indent=4
# ---------------------------------------------------------------
# ترجمة الشاشة: طبقة شفافة فوق نافذة اللعبة تعرض العربية مكان النص الأصلي
# (القراءة والذاكرة والنوافذ في screen/screen_core.py)
# ---------------------------------------------------------------
SCREEN_BUSY = 14  # تفاوت الألوان حول النص الذي لا يصلح معه المحو (قِيس على صور اللعبة: اللوحات أقل، والرسوم أكثر)


class ScreenOverlay(QtWidgets.QWidget):
    """نافذة بلا إطار، شفافة، لا تستقبل الفأرة ولا التركيز، فوق كل النوافذ."""

    def __init__(self):
        super().__init__(None)
        fl = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
              | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus
              | Qt.WindowType.NoDropShadowWindowHint)
        if sys.platform.startswith("linux"):
            fl |= Qt.WindowType.X11BypassWindowManagerHint  # فوق الألعاب بملء الشاشة في KWin
        self.setWindowFlags(fl)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        _aw = getattr(Qt.WidgetAttribute, "WA_MacAlwaysShowToolWindow", None)
        if _aw is not None:
            self.setAttribute(_aw)  # الماك يخفي نوافذ الأدوات حين تكون اللعبة في المقدمة
        self.setWindowTitle("Game Arabizer Overlay")
        self.items = []
        self.roll = None  # نص يصعد: (ما صعد من الورقة، وقته، السرعة، فرق المعروض عن المقيس، وقت الفرق)
        self._mt = QtCore.QTimer(self)
        self._mt.setInterval(16)
        self._mt.timeout.connect(super().update)  # الحركة هنا؛ وفي ستيم دك تحركها عملية الطبقة
        self.away = False  # اللاعب في برنامج آخر: لا يُرسم شيء حتى يعود للعبة
        self.alpha = 0.9
        self.adapt = True  # ألوان اللعبة نفسها (خلفية النص ولونه)، وإلا صندوق أسود
        self.blend = True  # «جزء من اللعبة»: يُمحى الأصل وتُكتب العربية مكانه. وإلا صندوق بلون اللعبة دائماً
        self.status = ""
        self.status_until = 0.0
        self.native_done = False
        self.excluded = False
        self._st = QtCore.QTimer(self)
        self._st.setSingleShot(True)
        self._st.timeout.connect(self.update)
        self.remote = None  # عملية الطبقة على شاشة gamescope الأولى (ستيم دك)
        self._dirty = False
        self._rt = QtCore.QTimer(self)
        self._rt.timeout.connect(self._remote_push)

    def update(self, *a):
        super().update(*a)
        self._dirty = True

    def remote_start(self):
        """وضع الألعاب: البرنامج على شاشة X غير الأولى فلا يعرض gamescope طبقته. نفتح طبقة صغيرة على الشاشة
        الأولى وننقل لها صورة الطبقة كلما تغيّرت."""
        disp = gamescope_overlay_display()
        screen_log("gamescope: شاشة البرنامج %s، الشاشة الأولى %s، التطبيق الظاهر %s" % (
            os.environ.get("DISPLAY"), gamescope_root_display(), gamescope_focused_app()) + "، ورقم البرنامج %s" % gamescope_own_app())
        if not disp or self.remote is not None:
            return False
        pr = QtCore.QProcess(self)
        env = QtCore.QProcessEnvironment.systemEnvironment()
        env.insert("DISPLAY", disp)
        env.insert("QT_QPA_PLATFORM", "xcb")
        env.insert("ARABIZER_NO_REDIRECT", "1")
        pr.setProcessEnvironment(env)

        def out():
            for ln in bytes(pr.readAllStandardOutput().data()).decode("utf-8", "replace").splitlines():
                screen_log("gamescope: طبقة الشاشة الأولى: %s" % ln[:200])

        def err():
            e = bytes(pr.readAllStandardError().data()).decode("utf-8", "replace").strip()
            if e:
                screen_log("gamescope: طبقة الشاشة الأولى (خطأ): %s" % e[-300:])
        pr.readyReadStandardOutput.connect(out)
        pr.readyReadStandardError.connect(err)
        script = os.path.abspath(sys.modules[__name__].__file__) if __name__ in sys.modules else os.path.abspath(sys.argv[0])
        pr.start(sys.executable, [script, "--overlay"])
        self.remote = pr
        self._dirty = True
        self._rt.start(120)
        screen_log("gamescope: الطبقة تُعرض على الشاشة %s" % disp)
        return True

    def _remote_push(self):
        pr = self.remote
        if pr is None or not self._dirty or pr.state() != QtCore.QProcess.ProcessState.Running:
            return
        self._dirty = False
        import base64
        img = QtGui.QImage(max(1, self.width()), max(1, self.height()), QtGui.QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        t0 = time.time()
        self.render(img, QtCore.QPoint(), QtGui.QRegion(), QtWidgets.QWidget.RenderFlag.DrawChildren)
        buf = QtCore.QBuffer()
        buf.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "PNG")
        msg = {"img": base64.b64encode(bytes(buf.data())).decode("ascii")}
        if self.roll and not self.away:
            msg["rise"] = (t0, self.roll[2], self._roll_off(t0), self.EASE)
        pr.write((json.dumps(msg) + "\n").encode("ascii"))

    def remote_stop(self):
        pr, self.remote = self.remote, None
        self._rt.stop()
        if pr is None:
            return
        try:
            pr.write(b'{"cmd": "quit"}\n')
            if not pr.waitForFinished(1500):
                pr.kill()
        except RuntimeError:
            pass

    def native_setup(self):
        """ضبط خاص بكل نظام بعد أن تُنشأ النافذة فعلاً. يعيد True إن كانت الطبقة مستثناة من التصوير."""
        if self.native_done:
            return self.excluded
        self.native_done = True
        try:
            wid = int(self.winId())
            plat = QtGui.QGuiApplication.platformName()  # offscreen (الفحص): المعرّف ليس نافذة نظام حقيقية
            if plat == "cocoa":
                mac_overlay_window(wid)
            elif plat == "windows":
                self.excluded = win_exclude_capture(wid)
            elif plat == "xcb":
                ok_ = x11_overlay_window(wid)
                if gamescope_session():
                    screen_log("gamescope: خاصية الطبقة فوق اللعبة %s" % ("ضُبطت" if ok_ else "فشلت"))
        except Exception as e:  # noqa — الطبقة تعمل بدونه، فقط قد لا تظهر فوق ملء الشاشة
            print("overlay native:", e)
        return self.excluded

    def mac_front(self, layer=0):
        """الماك: نعيد الطبقة للأمام (اللعبة بملء الشاشة قد تغطيها بعد تبديل المساحات)."""
        if self.native_done and QtGui.QGuiApplication.platformName() == "cocoa":
            try:
                mac_overlay_window(int(self.winId()), front_only=True, layer=layer)
            except Exception:  # noqa
                pass

    def set_away(self, on):
        if on != self.away:
            self.away = on
            self.update()

    def flash(self, text, ms=3500):
        self.status = text or ""
        self.status_until = time.time() + ms / 1000.0
        self._st.start(ms + 50)
        self.update()

    EASE = 0.35  # ثوانٍ يذوب فيها تصحيح المكان بدل أن يقفز

    def roll_at(self, now=None):
        """كم صعدت الورقة الآن."""
        at, t, v = self.roll[:3]
        now = now or time.time()
        return at + v * max(0.0, now - t) + self._roll_off(now)

    def _roll_off(self, now):
        off, since = self.roll[3:]
        return off * max(0.0, 1.0 - (now - since) / self.EASE)

    def set_roll(self, at=None, t=0.0, v=0.0):
        """نص يصعد: عند t كان قد صعد at نقطة، وسرعته v نقطة في الثانية. بلا at = النص ثابت."""
        if at is None:
            if self.roll:
                self.roll = None
                self._mt.stop()
                self.update()
            return
        now = time.time()
        off = self.roll_at(now) - (at + v * max(0.0, now - t)) if self.roll else 0.0
        self.roll = (at, t, v, off, now)
        if not self._mt.isActive() and self.remote is None:
            self._mt.start()
        self._dirty = True

    def set_items(self, items):
        """items: [(x, y, w, h, lh, n, text, look)] بإحداثيات الطبقة. look: من text_look ومعه "room" (فراغ بلون
        الخلفية حول النص: يسار، يمين، أعلى، أسفل)، أو None = صندوق أسود."""
        out = [None] * len(items)
        groups = screen_groups(items)
        for kind, g in groups:
            self._show(items, g, kind, out)
        for kind, g, cap in self._pairs(items, groups, out):  # نصان متجاوران بحجم واحد في اللعبة: حجم واحد هنا
            self._show(items, g, kind, out, cap)
        self.items = [it for it in out if it]
        self.update()

    def _show(self, items, g, kind, out, cap=None):
        looks = [items[i][7] for i in g]
        done = None
        if self.adapt and all(looks):
            busy = sorted(k["busy"] for k in looks)
            calm = busy[-1 if kind == "talk" else len(busy) // 2] <= SCREEN_BUSY and not any(k.get("moving") for k in looks) and (
                not self.roll or all(self._flat(k) for k in looks))
            if self.blend and calm:
                done = self._lay(items, g, kind, "erase", cap)
            if done is None and self.blend and kind != "talk" and len(g) > 1:  # خيار لا يتسع زره أو خلفه رسم: هو وحده في صندوق، لا القائمة كلها
                for i in g:
                    self._show(items, [i], "one", out, cap)
                return
        if done is None:  # خلفية متحركة أو مزخرفة، أو نص لا يتسع مكانه
            done = self._lay(items, g, kind, "box" if self.adapt and all(looks) else "dark", cap)
        for i, it in zip(g, done):
            out[i] = it

    @staticmethod
    def _flat(look):
        """خلفية بلون واحد تقريباً: محوها يصعد مع النص ولا يظهر له أثر."""
        px = [c for ln in look["bg"] for c in ln]
        return all(max(c[i] for c in px) - min(c[i] for c in px) < 30 for i in range(3))

    @staticmethod
    def _pairs(items, groups, out):
        """مجموعات نصها أكبر من نص مجاور لها بارتفاع الأصل نفسه (عمودان): [(النوع، المجموعة، الحجم المشترك)]."""
        res = []
        for kind, g in groups:
            top, end = items[g[0]][1], items[g[-1]][1] + items[g[-1]][3]
            size, lh = out[g[0]]["size"], items[g[-1]][4]
            near = [out[o[0]]["size"] for _k, o in groups if o is not g
                    and items[o[0]][1] < end and items[o[-1]][1] + items[o[-1]][3] > top
                    and min(lh, items[o[-1]][4]) > 0.8 * max(lh, items[o[-1]][4])]
            cap = min(near + [size])
            if cap < size:
                res.append((kind, g, max(cap, int(size * 0.7))))
        return res

    @staticmethod
    def _wrap(text, font, width, val=None):
        """أسطر النص بهذا الخط والعرض: (التخطيط، عرض أطول سطر). كلمة أعرض من المساحة تظهر في العرض."""
        t = QtGui.QTextLayout(text, font)
        o = QtGui.QTextOption(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignAbsolute)
        o.setTextDirection(Qt.LayoutDirection.RightToLeft)
        o.setWrapMode(QtGui.QTextOption.WrapMode.WordWrap)
        t.setTextOption(o)
        if val and ":" in text:  # قيمة الحقل بلونها في اللعبة
            f = QtGui.QTextLayout.FormatRange()
            f.start = text.index(":") + 1
            f.length = len(text) - f.start
            f.format.setForeground(QtGui.QColor(*val))
            t.setFormats([f])
        t.beginLayout()
        wide = 0.0
        while True:
            ln = t.createLine()
            if not ln.isValid():
                break
            ln.setLineWidth(max(10.0, width))
            wide = max(wide, ln.naturalTextWidth())
        t.endLayout()
        return t, wide

    def _lay(self, items, g, kind, mode, cap=None):
        """يرتّب مجموعة نصوص: مكان كل نص ومحاذاته وحجمه. mode: erase محو في المكان، box صندوق بلون اللعبة، dark أسود.
        يعيد None إن لم يتسع نص مكان الأصل (erase فقط)."""
        W, H = float(max(1, self.width())), float(max(1, self.height()))
        its = [items[i] for i in g]
        lhs = sorted(it[4] for it in its)
        lh = lhs[len(lhs) // 2]
        x0, x1 = min(it[0] for it in its), max(it[0] + it[2] for it in its)
        room = [(it[7] or {}).get("room") or (0, 0, 0, 0) for it in its]
        if mode != "erase":
            room = [(0, 0, 0, 0)] * len(its)
        wide = max(range(len(its)), key=lambda k: its[k][2])  # أعرض سطر يحدد لوحة الحوار
        rl, rr = room[wide][0], room[wide][1]
        same_mid = abs(2 * its[wide][0] + its[wide][2] - x0 - x1) < lh
        mids = [(it[7] or {}).get("mid") for it in its if it[5] > 1]
        centered = kind == "center" or (kind == "talk" and mids and all(mids)) or (kind == "talk" and mode == "erase" and rl > 1.5 * lh and abs(rl - rr) < lh and same_mid)
        spots = []  # (يسار، يمين، المحاذاة) المساحة المتاحة للعربية: -1 يسار، 0 وسط، 1 يمين
        for it, (l, r, _u, _d) in zip(its, room):
            x, w = it[0], it[2]
            if kind == "talk" and not centered:  # مرآة: بُعد العربية عن يمين اللوحة كبُعد الأصل عن يسارها
                spots.append((x0, max(x1, its[wide][0] + its[wide][2] + rr - rl), 1))
            elif kind == "left":  # من حافة اللعبة نفسها (المؤشر بجانبها)
                spots.append((x0, max(x + w, min(x + w + r - 0.3 * lh, x0 + 2.0 * (x1 - x0))), -1))
            else:
                m = max(0.0, min(l, r, 0.5 * w + 3 * lh) - 0.3 * lh)
                spots.append((x - m, x + w + m, 0))
        if mode == "erase":  # ما بجانبه في الصف مكانه له: لا تُكتب العربية فوقه
            for k, (it, (l, r, side)) in enumerate(zip(its, spots)):
                for o in items:
                    if o is it or min(it[1] + it[3], o[1] + o[3]) - max(it[1], o[1]) < 0.4 * min(it[4], o[4]):
                        continue
                    if o[0] >= it[0] + it[2] - 0.2 * lh:
                        r = max(it[0] + it[2], min(r, o[0]))
                    elif o[0] + o[2] <= it[0] + 0.2 * lh:
                        l = min(it[0], max(l, o[0] + o[2]))
                spots[k] = (l, r, side)
        if mode != "erase":  # الصندوق: هامش داخله، ويمتد إلى الجانبين داخل النافذة ما لم يغطِّ ترجمة أخرى
            spots = [self._widen(items, g, it, sp, kind, lh, x0, x1) for it, sp in zip(its, spots)]
        big = max(11, min(int(round(lh * 0.84)), cap or 80, 80))
        res = []
        for k, (it, (l, r, side)) in enumerate(zip(its, spots)):
            x, y, w, h, ilh, n, text, _look = it
            up, down = self._gaps(items, g[k], lh)
            if mode == "erase":
                up, down = min(up, room[k][2]), min(down, room[k][3])
            size = big
            low = max(11, int(big * 0.62)) if mode == "erase" else 11
            while True:
                f = QtGui.QFont(QtWidgets.QApplication.font())
                f.setWeight(QtGui.QFont.Weight.DemiBold)
                f.setPixelSize(size)
                t, tw = self._wrap(text, f, r - l)
                pitch = max((h - ilh) / (n - 1.0) if n > 1 else 0.0, size * 1.45)
                c = t.lineCount()
                if n > 1 and c > n:
                    pitch = max(size * 1.3, min(pitch, (h + down - ilh) / max(1.0, c - 1.0)))
                over = (c - 1) * pitch + ilh - h  # ما زاد عن ارتفاع الأصل
                fits = tw <= r - l + 0.5 and over <= down + (up if c > n else 0) + 0.5
                if fits or size <= low:
                    break
                size = max(low, size - max(1, size // 14))
            if not fits and mode == "erase":
                return None
            res.append({"text": text, "size": size, "l": l, "r": r, "side": side, "n": c})
        one = sorted(x["size"] for x in res)
        if len(res) > 1:  # حجم واحد في المجموعة (إلا نصاً طويلاً يحتاج أصغر بكثير)
            one = max(one[0], int(one[len(one) // 2] * 0.8))
        else:
            one = one[0]
        return [self._place(items, g[k], x, min(x["size"], one), mode, lh, (W, H)) for k, x in enumerate(res)] \
            if mode == "erase" or kind != "talk" or len(g) == 1 else \
            self._join([self._place(items, g[k], x, min(x["size"], one), mode, lh, (W, H)) for k, x in enumerate(res)])

    def _widen(self, items, g, it, spot, kind, lh, x0, x1):
        """مساحة النص في صندوق: عرض الأصل، ويزيد إن كان الأصل قصيراً (العربية قد تكون أطول)."""
        l, r, side = spot
        if kind in ("talk", "left", "center"):
            l, r = min(l, x0), max(r, x1)
        more = max(0.0, min(10 * lh, 1.6 * (r - l)) - (r - l)) if len(it[6]) * 0.5 * lh > r - l else 0.0
        a, b = l - (0 if side < 0 else more if side > 0 else more / 2), r + (0 if side > 0 else more if side < 0 else more / 2)
        pad = 0.8 * lh
        for i, o in enumerate(items):
            if i in g or o[1] >= it[1] + it[3] + 0.3 * lh or o[1] + o[3] <= it[1] - 0.3 * lh:
                continue
            if o[0] >= r - 1:
                b = max(r, min(b, o[0] - pad))
            elif o[0] + o[2] <= l + 1:
                a = min(l, max(a, o[0] + o[2] + pad))
        return max(0.4 * lh, a), min(self.width() - 0.4 * lh, b), side

    def _gaps(self, items, i, lh):
        """الفراغ فوق النص وتحته حتى أقرب نص مترجم أو طرف النافذة."""
        x, y, w, h = items[i][:4]
        up, down = y - 2.0, self.height() - y - h - 2.0
        for j, o in enumerate(items):
            if j == i or o[0] >= x + w + lh or o[0] + o[2] <= x - lh:
                continue
            if o[1] >= y + h * 0.5:
                down = min(down, o[1] - y - h - 0.35 * lh)
            elif o[1] + o[3] <= y + h * 0.5:
                up = min(up, y - o[1] - o[3] - 0.35 * lh)
        if self.roll:  # الورقة أطول من الشاشة: لا طرف لها
            up, down = min(up if up != y - 2.0 else lh, lh), min(down if down != self.height() - y - h - 2.0 else lh, lh)
        return max(0.0, up), max(0.0, down)

    def _place(self, items, i, x, size, mode, lh, win):
        """عنصر جاهز للرسم: أسطر النص بأماكنها، والمساحة التي تغطي الأصل."""
        ox, oy, ow, oh, ilh, n, text, look = items[i]
        f = QtGui.QFont(QtWidgets.QApplication.font())
        f.setWeight(QtGui.QFont.Weight.DemiBold)
        f.setPixelSize(size)
        l, r, side = x["l"], x["r"], x["side"]
        val = look.get("val") if look and mode == "erase" and not look["faint"] else None
        t, tw = self._wrap(text, f, r - l, val)
        up, down = self._gaps(items, i, lh)
        if mode == "erase":
            room = look.get("room") or (0, 0, 0, 0)
            up, down = min(up, room[2]), min(down, room[3])
        c = t.lineCount()
        pitch = max((oh - ilh) / (n - 1.0) if n > 1 else 0.0, size * 1.45)
        if c > 1:
            pitch = max(size * 1.2, min(pitch, (oh + up + down - ilh) / (c - 1.0)))
        keep = c
        while keep > 1 and (keep - 1) * pitch + ilh > oh + up + down + 1:
            keep -= 1  # لا مكان حتى بأصغر خط: ما لا يتسع يُختصر بثلاث نقاط ولا يغطي ما تحته
        if keep < c or tw > r - l + 0.5:
            cut = t.lineAt(keep - 1).textStart()
            tail = QtGui.QFontMetricsF(f).elidedText(text[cut:], Qt.TextElideMode.ElideRight, r - l)
            t, tw = self._wrap(text[:cut] + tail, f, r - l, val)
            keep = min(keep, t.lineCount())
        tall = (keep - 1) * pitch + ilh
        top = oy if tall > oh or n > 1 else oy + (oh - tall) / 2.0
        if n > 1 and keep == 1:
            top = oy + (oh - ilh) / 2.0 if side == 0 else oy
        top -= max(0.0, top + tall - (oy + oh + down))
        lines, ink = [], QtCore.QRectF()
        for k in range(keep):
            ln = t.lineAt(k)
            nr = ln.naturalTextRect()
            at = r - nr.width() if side > 0 else l if side < 0 else (l + r - nr.width()) / 2.0
            y = top + ilh / 2.0 + k * pitch - ln.height() / 2.0
            lines.append((ln, QtCore.QPointF(at - nr.x(), y - ln.y())))
            ink = ink.united(QtCore.QRectF(at, top + k * pitch, nr.width(), ilh))
        pad = max(3.0, ilh * 0.2)
        cover = QtCore.QRectF(ox, oy, ow, oh)
        if mode == "erase":
            room = [min(pad, v) for v in look.get("room") or (pad,) * 4]  # المحو لا يمس إطار الزر
            rect = cover.adjusted(-room[0], -room[2], room[1], room[3])
            patch, fg = self._patch(look["bg"], rect, pad, room, look.get("cut")), QtGui.QColor(*look["fg"])
            fill = None
        else:
            rect = cover.united(ink).adjusted(-0.45 * lh, -0.2 * lh, 0.45 * lh, 0.2 * lh)
            patch = None
            fill = look["box"] if mode == "box" else None
            fg = QtGui.QColor(*readable(look["fg"], [fill], 4.5)) if fill else QtGui.QColor(255, 255, 255)
            fill = QtGui.QColor(*fill) if fill else None
        if self.roll:
            more = min(lh, max(0.35 * lh, self.roll[2] * 0.05))  # صورة الشاشة تسبق رسمنا أو تتأخر عنه قليلاً
            rect = rect.adjusted(0, -more, 0, more)
            if patch is not None:
                patch = self._patch(look["bg"], rect, pad)
        else:
            rect = rect.intersected(QtCore.QRectF(0, 0, win[0], win[1]))
        return {"text": text, "mode": mode, "rect": rect, "ink": ink, "layout": t, "lines": lines, "size": size,
                "patch": patch, "fill": fill, "fg": fg, "shade": mode == "erase" and look["faint"], "box": rect if mode != "erase" else None}

    @staticmethod
    def _join(its):
        """اسم المتكلم وجمله في صندوق واحد لا في قطع متراصة."""
        r = QtCore.QRectF()
        for it in its:
            r = r.united(it["rect"])
        main = max(its, key=lambda it: len(it["text"]))
        for it in its:
            it["rect"] = r
            it["box"] = None
            it["fill"] = main["fill"]
            if main["fill"]:
                c = main["fill"]
                fg = it["fg"]
                it["fg"] = QtGui.QColor(*readable((fg.red(), fg.green(), fg.blue()), [(c.red(), c.green(), c.blue())], 4.5))
        its[0]["box"] = r
        return its

    @staticmethod
    def _patch(bg, rect, pad, room=None, cut=False):
        """خلفية النص بلا حروفه، ممدودة بنعومة، وحوافها تذوب في اللعبة فلا يظهر لها إطار. room: ما زاد عن النص من كل
        جهة، ولا تذوب الحافة إلا فيه وقليل بعده: ما ذاب فوق الحروف ظهر منها طرف (ذيل p، وآخر حرف من حقل ملاصق)."""
        w, h = max(1, int(round(rect.width()))), max(1, int(round(rect.height())))
        small = QtGui.QImage(len(bg[0]), len(bg), QtGui.QImage.Format.Format_RGB32)
        for j, line in enumerate(bg):
            for i, c in enumerate(line):
                small.setPixelColor(i, j, QtGui.QColor(*c))
        img = QtGui.QImage(w, h, QtGui.QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QtGui.QPainter(img)
        p.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(QtCore.QRectF(0, 0, w, h), small)
        p.setCompositionMode(QtGui.QPainter.CompositionMode.CompositionMode_DestinationIn)
        room, side = room or (pad,) * 4, 0 if cut else 0.3 * pad
        for x1, y1, size, ends, more in ((w, 0, w, room[:2], side), (0, h, h, room[2:], 0.2 * pad)):
            gr = QtGui.QLinearGradient(0, 0, x1, y1)
            a, b = [min(0.45, min(0.6 * pad, v + more) / size) for v in ends]
            for at, al in ((0, 0 if a else 255), (a, 255), (1 - b, 255), (1, 0 if b else 255)):
                gr.setColorAt(at, QtGui.QColor(0, 0, 0, al))
            p.fillRect(QtCore.QRectF(0, 0, w, h), gr)
        p.end()
        return img

    def paintEvent(self, ev):
        if self.away:
            return
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QtGui.QPainter.RenderHint.TextAntialiasing)
        dark = QtGui.QColor(25, 27, 32, int(255 * max(0.3, min(1.0, self.alpha))))
        p.setPen(Qt.PenStyle.NoPen)
        if self.roll:
            p.save()
            p.translate(0, -self.roll_at())
        for it in self.items:  # الخلفيات أولاً: محو نص لا يمس ترجمة بجانبه
            if it["patch"] is not None:
                p.drawImage(it["rect"], it["patch"])
            elif it["box"] is not None:
                p.setBrush(it["fill"] or dark)
                p.drawRoundedRect(it["box"], 7, 7)
        for it in self.items:
            if it["shade"]:
                p.setPen(QtGui.QColor(0, 0, 0, 150) if it["fg"].lightness() > 127 else QtGui.QColor(255, 255, 255, 150))
                for ln, at in it["lines"]:
                    ln.draw(p, at + QtCore.QPointF(1, 1))
            p.setPen(it["fg"])
            for ln, at in it["lines"]:
                ln.draw(p, at)
        if self.roll:
            p.restore()
        if self.status and time.time() < self.status_until and not (self.roll and self.remote):
            f = QtGui.QFont(QtWidgets.QApplication.font())
            f.setPixelSize(13)
            f.setWeight(QtGui.QFont.Weight.DemiBold)
            p.setFont(f)
            fm = QtGui.QFontMetricsF(f)
            t = "ع  " + self.status
            tw = min(fm.horizontalAdvance(t) + 24, self.width() - 16)
            r = QtCore.QRectF(self.width() - tw - 10, 10, tw, 28)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QtGui.QColor(25, 27, 32, 235))
            p.drawRoundedRect(r, 14, 14)
            p.setPen(QtGui.QColor("#E0BC72"))
            p.drawText(r.adjusted(12, 0, -12, 0), int(Qt.AlignmentFlag.AlignCenter), fm.elidedText(
                t, Qt.TextElideMode.ElideLeft, r.width() - 24))
        p.end()


def qt_window_rect(w):
    """(مكان نافذة نظام بنقاط Qt، تكبير شاشتها) على ويندوز وX11."""
    x, y, ww, hh, d = window_points(w, [s.geometry().getRect() + (float(s.devicePixelRatio()) or 1.0,)
                                        for s in QtGui.QGuiApplication.screens()])
    return QtCore.QRect(x, y, ww, hh), d


def qt_grab_rect(r):
    """صورة جزء من الشاشة (بنقاط Qt) من الشاشة التي هو فيها."""
    scr = QtGui.QGuiApplication.screenAt(r.center()) or QtGui.QGuiApplication.primaryScreen()
    g = scr.geometry()
    return scr.grabWindow(0, r.x() - g.x(), r.y() - g.y(), r.width(), r.height()).toImage()


class ScreenSession(QtCore.QObject):
    """جلسة ترجمة شاشة لنافذة واحدة: تتبع مكانها، تصوّرها دورياً، تقرأ النص في الخلفية،
    تترجم ما لم يُترجم من قبل (مع الذاكرة) وتعرضه في الطبقة."""

    def __init__(self, main, win, root=None, backend=None, grab=None, on_end=None, grab_bg=False):
        """grab_bg: دالة التصوير بطيئة (gamescope: أداة خارجية لكل لقطة) فتعمل في خيط خلفي لا يجمّد الواجهة."""
        super().__init__(main)
        self.grab_bg = grab_bg
        self.main = main
        self.win = dict(win)
        self.root = root
        self.backend = backend or screen_backend()[0]
        self.lang = GameLang(screen_mem_key(root, win), (cfg.get("source_lang") or "auto").strip(), root)
        self.memory = ScreenMemory(screen_mem_key(root, win))
        if root:  # ملفات كبيرة: في الخلفية، وما ظهر قبلها يُترجم كالمعتاد
            threading.Thread(target=self._game_memory, daemon=True).start()
        self.regions = screen_regions_get(screen_mem_key(root, win))  # مناطق القراءة (فارغة = النافذة كلها)
        self.ctx = ScreenContext()
        self.tr = ScreenTranslator(main.live, make=self._translator, scene=self.ctx.scene)
        self.better = {}       # ترجمات حسّنتها خدمة اللاعب ونصها على الشاشة الآن: تحل حين يغيب، فلا يتبدل ما يقرؤه
        ai = screen_ai_services(cfg, root)
        self.refiner = ScreenRefiner(
            screen_mem_key(root, win), self._translator, ai,
            lambda s, t: main.bridge.ui.emit(lambda: self._refined(s, t))) if ai else None
        self.grab = grab
        self.on_end = on_end
        self.mac = sys.platform == "darwin" and grab is None and int(win.get("id") or 0) > 0
        self.overlay = ScreenOverlay()
        try:
            self.overlay.alpha = float(cfg.get("screen_alpha", 0.9))
        except (TypeError, ValueError):
            pass
        self.overlay.adapt = cfg.get("screen_adapt", True) is not False
        self.overlay.blend = cfg.get("screen_adapt") is None
        self.paras = []        # آخر فقرات مقروءة بإحداثيات الطبقة
        self.logos = set()     # شعارات تُركت (تُسجَّل مرة واحدة)
        self.scene = {}        # ألوان ما خلف كل نص في آخر قراءة: هل يتحرك؟
        self.prev_keys = set()
        self.inflight = set()
        self.skip = {}         # نص فشلت ترجمته (أو بقي كما هو) ← وقت إعادة المحاولة
        self.sig = None
        self.last = None       # آخر قراءة: مصغّرتها ومقاسها ونصوصها (changed_zone)
        self.t_full = 0.0      # وقت آخر قراءة للشاشة كلها
        self.typing = ScreenTyping()
        self.scroll = ScreenRoll()
        self.t_shot = 0.0      # وقت آخر لقطة
        self.drawn = None      # ما رُتّب من نص يصعد: لا يُرتَّب ثانية مع كل قراءة
        self.read_sig = None   # مصغّرة آخر لقطة قُرئت
        self.unit = (1.0, 1.0)  # مقاس الطبقة، فتصير الأماكن نسباً من الشاشة
        self.holding = []      # أماكن نصوص تُكتب الآن (نسب)
        self.seen = []         # أماكن ظهر فيها نص قريباً [(المكان، الوقت)]
        self.calm = 0          # قراءات متتالية تغيّر فيها المشهد وبقي نصه
        self.busy = False
        self.away = False      # نافذة برنامج آخر فوق اللعبة: لا تصوير ولا قراءة
        self.hidden = False    # نافذة اللعبة مصغّرة (ويندوز ولينكس): موجودة ولا مكان لها
        self.dark_at, self.dark_told = None, False
        self.moved = False     # مكان النافذة يُتابَع مباشرة (الماك)، فقراءة بمقاس قديم تُترك
        self.next_at = 0.0     # لا لقطة قبل هذا الوقت
        self.still = 0         # لقطات متتالية بلا تغيّر
        self.reread = 6        # ثواني القراءة الاحتياطية والشاشة ثابتة
        self.alive = True
        self.misses = 0
        self.errors = 0
        self.n_ocr = 0
        self.n_tr = 0
        self.last_err = ""
        self.tmp = mac_shot_tmp()
        self.timer = QtCore.QTimer(self)
        self.timer.setInterval(max(400, int(cfg.get("screen_interval") or 1200)))
        self.timer.timeout.connect(self.tick)
        self.follow = QtCore.QTimer(self)
        self.follow.setInterval(300)
        self.follow.timeout.connect(self.follow_window)

    # ---------- التشغيل والإيقاف ----------
    def start(self):
        os.makedirs(SCREEN_DIR, exist_ok=True)
        threading.Thread(target=local_model_rest, daemon=True).start()
        prov = cfg.get("provider") or "google"
        if is_ai_provider(prov) and cfg.get("live_fast", True):
            prov = cfg.get("live_fast_provider", "google") + " (بدل %s أثناء اللعب)" % prov
        screen_log("— بدء: %s | قراءة: %s | الترجمة: %s | لغة: %s" % (
            window_label(self.win), "%s %s" % (self.backend, rapid_kind()) if self.backend == "rapidocr" else self.backend,
            prov, self.lang.lang))
        self.place(self.win)
        self.accessory = False
        if QtGui.QGuiApplication.platformName() == "cocoa":
            # قبل عرض الطبقة: تطبيق مساعد يُسمح له بالظهور فوق لعبة بملء الشاشة
            self.accessory = mac_accessory_mode(True)
        if QtGui.QGuiApplication.platformName() == "xcb":
            # وضع الألعاب: gamescope يقرأ خاصية الطبقة حين تظهر النافذة، فنضبطها قبل الإظهار (winId ينشئها بلا إظهار)
            self.overlay.native_setup()
        self.overlay.show()
        self.overlay.native_setup()
        self.overlay.raise_()
        if QtGui.QGuiApplication.platformName() == "xcb":
            try:
                self.overlay.remote_start()
            except Exception as e:  # noqa
                screen_log("gamescope: تعذر فتح الطبقة على الشاشة الأولى: %s" % e)
        self.overlay.flash("ترجمة الشاشة تعمل — %s للإيقاف" % screen_hotkey_text(), 4000)
        self.timer.start()
        if self.grab is None:
            self.watch()
            self.follow.start()
        QtCore.QTimer.singleShot(60, self.tick)

    def stop(self):
        if not self.alive:
            return
        self.alive = False
        self.timer.stop()
        self.follow.stop()
        self.tr.close()
        if self.refiner:
            self.refiner.close()
        for s, t in self.better.items():
            self.memory.put(s, t)
        self.memory.save()
        threading.Thread(target=readers_shut, daemon=True).start()  # في الخلفية: قد تكون قراءة جارية
        try:
            self.overlay.remote_stop()
            self.overlay.hide()
            self.overlay.deleteLater()
        except RuntimeError:
            pass
        if getattr(self, "accessory", False):
            self.accessory = False
            mac_accessory_mode(False)  # تعود أيقونة البرنامج إلى الـ Dock
        try:
            os.remove(self.tmp)
        except OSError:
            pass

    def end(self, msg):
        """انتهت الجلسة من تلقاء نفسها (أُغلقت اللعبة / خطأ متكرر)."""
        if not self.alive:
            return
        screen_log("انتهت وحدها: %s" % msg)
        self.stop()
        if self.on_end:
            self.on_end(self, msg)

    # ---------- مكان النافذة ----------
    def _points(self, w):
        """(مكان النافذة بنقاط Qt، تكبير شاشتها)."""
        if self.mac:  # الماك يعطي النقاط مباشرة
            return QtCore.QRect(int(round(w["x"])), int(round(w["y"])), max(1, int(round(w["w"]))),
                                max(1, int(round(w["h"])))), 1.0
        return qt_window_rect(w)

    def _dpr(self, w):
        return self._points(w)[1]

    def geom_rect(self, w):
        return self._points(w)[0]

    def place(self, w):
        r = self.geom_rect(w)
        if r != self.overlay.geometry():
            same_size = r.size() == self.overlay.size()
            self.overlay.setGeometry(r)
            if not same_size:
                self._forget()  # تغيّر الحجم: المواضع القديمة لم تعد صحيحة
                self.sig = None
                self.reread = 6
                self.overlay.set_items([])
        if self.mac and (w["id"] != self.win["id"] or w.get("layer") != self.win.get("layer")):
            screen_log("النافذة: %s  مستوى %s" % (window_label(dict(self.win, **w)), w.get("layer")))
        for k in ("x", "y", "w", "h") + (("id", "layer") if self.mac else ()):
            self.win[k] = w[k]

    def watch(self):
        """انتقل اللاعب إلى برنامج آخر ← تختفي الترجمة ويتوقف التصوير، ويعودان وحدهما حين يرجع للعبة."""
        try:
            st, w = game_view(self.win)
        except Exception:  # noqa — لا نعرف: تبقى الترجمة كما كانت
            st, w = "front", None
        self.moved = w is not None
        if st != "front":
            self.overlay.set_away(True)  # «absent»: يكمل mac_track ليعرف هل أُغلقت أم في مساحة أخرى
        elif w and self.mac:
            self.place(w)
            self._log_place()
        self.hidden = st == "hidden"
        away = st in ("covered", "hidden")
        if away == self.away:
            return
        self.away = away
        screen_log(("اللعبة مصغّرة: توقفت القراءة" if self.hidden else "برنامج آخر فوق اللعبة: توقفت القراءة") if away
                   else "عاد اللاعب للعبة")
        if not away:  # تظهر الترجمة مع أول لقطة (apply)، فلا يظهر نص مشهد مضى
            self.scroll.reset()
            self.next_at = 0.0
            self.tick()

    def _log_place(self):
        """الماك: هل وضع النظام الطبقة حيث طلبنا؟ يُسجَّل المكانان مع كل تغيّر (ملء الشاشة)."""
        g = self.overlay.geometry()
        want = (g.x(), g.y(), g.width(), g.height())
        if want == getattr(self, "_placed", None):
            return
        self._placed = want
        real = [(o["x"], o["y"], o["w"], o["h"]) for o in _MacWindows.list() if o["pid"] == os.getpid() and o["layer"] >= 1000]
        screen_log("مكان الطبقة: طلبنا %s، وعلى الشاشة %s" % (want, real))

    def follow_window(self):
        if not self.alive:
            return
        self.watch()
        if self.mac:
            return
        if self.hidden:
            self.misses = 0
            return
        try:
            w = window_by_id(self.win["id"])
            if not w and self.misses:
                w = window_again(self.win)
                if w:
                    screen_log("النافذة: %s" % window_label(w))
                    self.win["id"] = w["id"]
        except Exception:  # noqa
            w = None
        if not w or w["w"] < 50:
            self.misses += 1
            if self.misses >= 6:
                self.end("أُغلقت نافذة اللعبة — توقفت ترجمة الشاشة")
            return
        self.misses = 0
        self.place(w)
        if sys.platform.startswith("linux"):
            self.overlay.raise_()

    # ---------- التصوير ----------
    @staticmethod
    def _blank(img):
        s = img.scaled(16, 16, Qt.AspectRatioMode.IgnoreAspectRatio).convertToFormat(QtGui.QImage.Format.Format_Grayscale8)
        b = bytes(s.constBits())[:s.sizeInBytes()]
        return not b or max(b) - min(b) < 4

    def _grab_qt(self):
        if self.grab is not None:
            return self.grab(self.win)
        r = self.geom_rect(self.win)
        scr = QtGui.QGuiApplication.screenAt(r.center()) or QtGui.QGuiApplication.primaryScreen()
        if sys.platform.startswith("linux"):
            img = scr.grabWindow(int(self.win["id"])).toImage()  # النافذة وحدها: طبقتنا ليست فيها
            if not img.isNull() and not self._blank(img):
                return img
        hide = not self.overlay.excluded
        if hide:  # التصوير من الشاشة نفسها: نخفي الطبقة لحظة كي لا نقرأ ترجمتنا
            self.overlay.setWindowOpacity(0.0)
            QtWidgets.QApplication.processEvents()
        try:
            img = qt_grab_rect(r)
            self._dark(img)
            return img
        finally:
            if hide:
                self.overlay.setWindowOpacity(1.0)

    DARK = 20  # ثوانٍ من لقطات سوداء قبل أن نقول إن اللعبة تحتكر الشاشة (شاشة تحميل سوداء أقصر)

    def _dark(self, img):
        """ويندوز: ملء الشاشة «الحصري» يعطي لقطات سوداء ولا تظهر فوقه الترجمة: يُقال للاعب ما يفعل، مرة واحدة."""
        if img.isNull() or not self._blank(img):
            self.dark_at = None
            return
        now = time.time()
        self.dark_at = self.dark_at or now
        if now - self.dark_at < self.DARK or self.dark_told:
            return
        self.dark_told = True
        only = os.name == "nt" and win_exclusive()
        screen_log("لقطات سوداء منذ %d ثانية، احتكار الشاشة: %s" % (self.DARK, only))
        if only:
            msg = "اللعبة بملء الشاشة «الحصري» فلا تظهر فوقها الترجمة: اختر من إعداداتها «نافذة بلا حدود» (Borderless)"
            self.overlay.flash(msg, 10000)
            self.main.statusBar().showMessage("🖥 " + msg)

    def tick(self):
        if not self.alive or self.busy or self.away or time.time() < self.next_at:
            return
        self.busy = True
        geom = dict(self.win)
        if self.mac:
            threading.Thread(target=self._work_mac, daemon=True).start()
            return
        if self.grab_bg:
            own = {int(x.internalWinId()) for x in QtWidgets.QApplication.topLevelWidgets()
                   if x is not self.overlay and x.isVisible() and x.internalWinId()}
            threading.Thread(target=self._work_bg, args=(geom, own), daemon=True).start()
            return
        try:
            img = self._grab_qt()
        except Exception as e:  # noqa
            self.busy = False
            self.fail(e)
            return
        if img is None or img.isNull():
            self.busy = False
            return
        threading.Thread(target=self._work, args=(img, geom), daemon=True).start()

    def mac_shot(self, w):
        """(صورة نافذة اللعبة بمقاسها، ما قُصّ من أعلاها)."""
        mac_capture(w["id"], self.tmp)
        img = QtGui.QImage(self.tmp)
        if img.isNull():
            raise RuntimeError("صورة النافذة فارغة")
        top = shot_extra_top(img.width(), img.height(), w["w"], w["h"])
        size = (img.width(), img.height(), w["w"], w["h"], top)
        if size != getattr(self, "_shot_size", None):
            self._shot_size = size
            screen_log("اللقطة %dx%d للنافذة %dx%d، زائد من أعلى %d" % size)
        return (img.copy(0, top, img.width(), img.height() - top) if top else img), top

    def _work_mac(self):
        try:
            t0 = time.time()
            w, st = mac_track(self.win)
            for _try in range(3):
                if not w:
                    self.main.bridge.ui.emit(lambda: self._mac_missing(st))
                    return
                t1 = time.time()
                img, top = self.mac_shot(w)
                self.t_last_cap = (t1 - t0, time.time() - t1)
                was = w
                w, st = mac_track(was)  # تغيّر مقاسها أثناء التصوير (دخول ملء الشاشة): لقطة بمقاس وإحداثيات بآخر
                if w and all(w[k] == was[k] for k in ("id", "w", "h")):
                    break
            else:
                self.main.bridge.ui.emit(lambda: self._later(300))
                return
            self._work(img, w, saved=not top)
        except Exception as e:  # noqa
            self.main.bridge.ui.emit(lambda e=e: (setattr(self, "busy", False), self.fail(e)))

    def _work_bg(self, geom, own=()):
        try:
            if gamescope_session() and gamescope_not_game(own):
                self.main.bridge.ui.emit(self._not_game)
                return
            t0 = time.time()
            img = self.grab(self.win)
            self.t_last_cap = (0.0, time.time() - t0)
            if img is None or img.isNull():
                raise RuntimeError("صورة الشاشة فارغة")
            if not getattr(self, "_bg_logged", False):  # أول لقطة: مقاسها ووقتها وهل هي سوداء (وضع الألعاب)
                self._bg_logged = True
                screen_log("أول لقطة: %dx%d في %.2fث%s" % (img.width(), img.height(), self.t_last_cap[1],
                                                          " — سوداء/فارغة" if self._blank(img) else ""))
            self._work(img, geom)
        except Exception as e:  # noqa
            self.main.bridge.ui.emit(lambda e=e: (setattr(self, "busy", False), self.fail(e)))

    def _not_game(self):
        """وضع الألعاب، وعلى الشاشة واجهة Steam أو هذا البرنامج: لا قراءة، وتختفي الترجمة حتى تعود اللعبة."""
        self.busy = False
        if self.alive and (self.paras or self.overlay.items):
            screen_log("ليست اللعبة على الشاشة: توقفت القراءة")
            self.sig = None
            self._forget()
            self.overlay.set_items([])

    def _later(self, ms):
        self.busy = False
        QtCore.QTimer.singleShot(ms, self.tick)

    def _mac_missing(self, st="gone"):
        self.busy = False
        if not self.alive:
            return
        if st == "hidden":  # اللعبة مفتوحة في مساحة أخرى أو مصغّرة: نخفي الترجمة وننتظر عودتها
            self.misses = 0
            if self.sig is not None or self.paras:
                screen_log("نافذة اللعبة غابت مؤقتاً — ننتظر عودتها")
            self.sig = None
            self._forget()
            self.overlay.set_items([])
            return
        self.misses += 1
        if self.misses >= 3:
            self.end("أُغلقت نافذة اللعبة — توقفت ترجمة الشاشة")

    @staticmethod
    def _pixels(img, r, w, h):
        """بكسلات RGB متراصة من مستطيل في الصورة بمقاس w×h، بلا تنعيم (المزج يخلط لون النص بالخلفية)."""
        s = img.copy(r).scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation
                               ).convertToFormat(QtGui.QImage.Format.Format_RGB888)
        bpl, raw = s.bytesPerLine(), bytes(s.constBits())
        return b"".join(raw[y * bpl:y * bpl + w * 3] for y in range(h))

    def _cut(self, img, ln, above=None):
        """سطر واحد فيه أكثر من نص: يُقطع كما هو في الصورة. above: السطر الذي فوقه ← نسبة وضوح السطر إليه."""
        try:
            if above:
                tone = []
                for q in (ln, above):
                    r = QtCore.QRectF(q["x"], q["y"], q["w"], q["h"]).toAlignedRect().intersected(img.rect())
                    w, h = min(200, r.width()), min(24, r.height())
                    tone.append(line_tone(self._pixels(img, r, w, h), w, h))
                return tone[0] / float(max(1, tone[1]))
            r = QtCore.QRectF(ln["x"], ln["y"], ln["w"], ln["h"]).toAlignedRect().intersected(img.rect())
            h = min(32, r.height())
            w = min(900, r.width() * h // max(1, r.height()))
            return cut_line(ln, self._pixels(img, r, w, h), w, h)
        except Exception:  # noqa — تحسين فقط
            return 1.0 if above else [ln]

    def _no_icon(self, img, p):
        """يفصل يد المؤشر عن نص القائمة: تبقى ظاهرة ولا تدخل الترجمة."""
        if p["n"] != 1 or " " not in p["text"]:
            return p
        try:
            m = p["h"] * 0.3
            r = QtCore.QRectF(p["x"] - m, p["y"] - m, min(p["w"] + m, p["h"] * 6.0), p["h"] + 2 * m)
            r = r.toAlignedRect().intersected(img.rect())
            h = min(48, r.height())
            k = r.height() / float(max(1, h))
            w = max(1, int(r.width() / k))
            ic = leading_icon(self._pixels(img, r, w, h), w, h)
            if not ic:
                return p
            x = r.x() + (ic[0] + 1.5) * k
            y0, y1 = r.y() + (ic[1] - 1) * k, r.y() + (ic[2] + 2) * k
            return dict(p, text=strip_icon_text(p["text"]), x=max(x, p["x"]), y=y0,
                        w=p["x"] + p["w"] - max(x, p["x"]), h=y1 - y0, lh=y1 - y0)
        except Exception:  # noqa — تحسين فقط
            return p

    def _trim(self, img, p):
        """مربع سطر أطول من حروفه ويمس إطار الزر: يعود إلى قدر الحروف، ومعه "edge" أقرب إطار إليه فلا يُقاس ولا يُمحى."""
        if p["n"] != 1:
            return p
        try:
            m = p["h"] * 0.25
            r = QtCore.QRectF(p["x"] - m, p["y"] - m, p["w"] + 2 * m, p["h"] + 2 * m).toAlignedRect().intersected(img.rect())
            w, h = min(160, r.width()), min(64, r.height())
            at = ink_rows(self._pixels(img, r, w, h), w, h, int(w * m / max(1, r.width())))
            if not at:
                return p
            k = r.height() / float(h)
            top, low, a, b = (r.y() + v * k for v in at)
            m = 0.2 * (low - top)
            y0, y1 = max(p["y"], top - min(m, (top - a) * 0.4)), min(p["y"] + p["h"], low + min(m, (b - low) * 0.4))
            if y1 - y0 <= 0.3 * p["h"]:
                return p
            lh, y0, y1 = y1 - y0, min(y0, max(top, p["y"] - 0.15 * p["h"])), max(y1, min(low, p["y"] + 1.15 * p["h"]))  # ذيل y وp خارج مربع القارئ يُمحى مع حروفه
            return dict(p, y=y0, h=y1 - y0, lh=lh, edge=max(1.0, min(y0 - a if at[2] > 0 else m, b - y1 if at[3] < h else m)),
                        walls=(y0 - a if at[2] > 0 else 1e9, b - y1 if at[3] < h else 1e9))
        except Exception:  # noqa — تحسين فقط
            return p

    def _look(self, img, p, kx, ky, near=0.2):
        """لون الخلفية حول الفقرة ولون نصها من الصورة نفسها (عينات قليلة: أجزاء من الألف من الثانية)."""
        try:
            m = max(2.0, min(p["lh"] * ky * near, p.get("edge", 1e9) * 0.8))
            up, down = [min(m, max(0.0, v - 1)) for v in p.get("walls", (1e9, 1e9))]  # الإطار خارج ما يُقاس
            mx = 0 if p.get("cut") or (p.get("look") or {}).get("cut") else m  # حقل ملاصق: هامشه آخر حرف من جاره
            r = QtCore.QRectF(p["x"] * kx - mx, p["y"] * ky - up, p["w"] * kx + 2 * mx, p["h"] * ky + up + down)
            r = r.toAlignedRect().intersected(img.rect())
            w, h = min(96, r.width()), min(40, r.height())
            if w < 16 or h < 8:
                return None
            px, pad = self._pixels(img, r, w, h), max(1, int(round(m * h / r.height())))
            k = text_look(px, w, h, pad)
            inks = k and p["n"] == 1 and field_ink(px, w, h, p.get("text") or p.get("src") or "", k)
            if inks:
                k["fg"], k["val"] = inks
            if k:
                k["room"] = [v + (m if i > 1 else mx) for i, v in enumerate(self._room(img, r, k["bg"]))]
                if mx and (k["busy"] < 14 or "walls" in p):
                    n = min(int(m * 1.5) + 1, r.width() // 2)
                    for i, x in enumerate((r.x(), r.x() + r.width() - n)):  # زاوية الإطار بجانب النص لا تُمحى
                        c = min(12, n)
                        deep = corner_depth(self._pixels(img, QtCore.QRect(x, r.y(), n, r.height()), c, h), c, h, pad, k["bg"], i == 0)
                        if deep:
                            k["room"][i] = max(0.0, m - (deep + 1) * n / float(c))
                if "walls" in p:  # عُرفت لوحته بين إطارين: خلفيته هادئة ولو مسّ القياس الإطار، والمحو يقف عنده
                    k["busy"] = min(k["busy"], 8)
                    k["room"][2:] = [max(0.0, min(v, u)) for v, u in zip(k["room"][2:], p["walls"])]
                if k["busy"] > SCREEN_BUSY and near > 0.1:  # قد يكون ما حوله حافة لوحة قريبة لا رسماً خلفه
                    q = ScreenSession._look(self, img, p, kx, ky, 0.07)
                    k = q if q and q["busy"] <= SCREEN_BUSY else k
            return k
        except Exception:  # noqa — التلوين تحسين فقط: يبقى الصندوق الداكن
            return None

    def _relook(self, img, geom):
        """النص كما هو وخلفيته تغيّرت قليلاً (مؤشر الفأرة ابتعد عن زر): ألوان المحو من جديد بلا قراءة، وإلا None."""
        old = self.paras
        d = self._dpr(geom)
        kx, ky = img.width() / max(1.0, geom["w"] / d), img.height() / max(1.0, geom["h"] / d)
        new, moved = [], False
        for p in old:
            a = p.get("look")
            b = self._look(img, p, kx, ky) if a and not a.get("moving") else None
            if b and look_moved(a, b, 6):
                moved = True
                u, v, w, h = b["room"]
                b.update(room=(u / kx, v / kx, w / ky, h / ky), mid=a.get("mid"), cut=a.get("cut"))
                p = dict(p, look=b)
            new.append(p)
        if not moved:
            return None
        clamp_rooms(new)
        agree_inks(new)
        return old, new

    @staticmethod
    def _room(img, r, bg):
        """الفراغ بلون الخلفية حول النص (يسار، يمين، أعلى، أسفل) ببكسلات الصورة: حدود لوحة الحوار أو الزر."""
        out = []
        step = max(2, r.height() // 12)
        mean = lambda cs: tuple(sum(c[i] for c in cs) // len(cs) for i in range(3))  # noqa: E731
        edges = (mean([ln[0] for ln in bg]), mean([ln[-1] for ln in bg]), mean(bg[0]), mean(bg[-1]))
        L, T, R, B = r.x(), r.y(), r.x() + r.width(), r.y() + r.height()
        zones = ((0, T, L, r.height()), (R, T, img.width() - R, r.height()),
                 (L, max(0, T - 4 * r.height()), r.width(), min(T, 4 * r.height())),
                 (L, B, r.width(), min(img.height() - B, 4 * r.height())))
        for k, ((x, y, w, h), base) in enumerate(zip(zones, edges)):
            n = (w if k < 2 else h) // step
            if n < 1:
                out.append(w if k < 2 else h)
                continue
            s = img.copy(x, y, w, h)
            turn = {0: 90, 1: 90, 2: 0, 3: 0}[k]
            m = 5 if k < 2 else 12
            s = s.scaled(*((n, m) if k < 2 else (m, n)), Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
            if turn:  # الأعمدة صفوفاً: القراءة صفاً صفاً من طرف النص
                s = s.transformed(QtGui.QTransform().rotate(turn))
            if k in (0, 2):
                s = s.transformed(QtGui.QTransform().scale(1, -1))
            s = s.convertToFormat(QtGui.QImage.Format.Format_RGB888)
            bpl, raw = s.bytesPerLine(), bytes(s.constBits())
            px = b"".join(raw[j * bpl:j * bpl + s.width() * 3] for j in range(s.height()))
            out.append(free_run(px, s.height(), s.width(), base) * step)
        return out

    def _settle(self, paras):
        """خلفية تتغير وراء نص ثابت في ثلاث قراءات متتالية: لعبة تتحرك وراءه. صندوق بلون ثابت لا يومض."""
        now = time.time()
        for p in paras:
            k = p.get("look")
            if not k:
                continue
            old = self.scene.get((screen_norm(p["src"]), int(p["y"] // max(1.0, 2 * p["lh"]))))
            n = 0
            if old:
                n = old["n"] if old["n"] >= 3 else old["n"] + 1 if look_moved(old["look"], k) else 0
            if n >= 3:
                p["look"] = dict(k, moving=True, box=old["box"], fg=old["fg"])
            self.scene[(screen_norm(p["src"]), int(p["y"] // max(1.0, 2 * p["lh"])))] = {
                "look": k, "n": n, "box": old["box"] if n >= 3 else k["box"], "fg": old["fg"] if n >= 3 else k["fg"], "t": now}
        self.scene = {a: b for a, b in self.scene.items() if now - b["t"] < 20}

    def _unread(self, sig, changed):
        """لقطة تغيّرت ولا تحتاج قراءة الآن: "typing" حوار ما زال يُكتب (يُقرأ حين يتوقف، أو كل نصف ثانية إن كان المشهد
        خلفه يتحرك)، أو "scene" مشهد يتحرك حول نص لم يتغير (تُقرأ كل ثانية لأن نصاً قد يظهر في مكان جديد). وإلا False."""
        due = time.time() - getattr(self, "t_last_read", 0)
        if self.holding:
            return "typing" if due < 0.5 and spot_changed(self.sig, sig, self.holding) else False
        if changed and self.calm >= 3 and self.seen and due < 1.0 and not spot_changed(
                self.read_sig, sig, [r for r, _t in self.seen]):
            return "scene"
        return False

    def _zone(self, img, sig):
        """الجزء المتغير وحده للقارئ الذي يعمل على المعالج (لينكس وستيم دك): صندوق الحوار لا الشاشة كلها.
        والشاشة كلها كل 10 ثوانٍ، فلا يبقى خطأ قراءة قديم."""
        last = self.last
        if self.backend != "rapidocr" or not self.lang.sure or self.sig is None or not last or time.time() - self.t_full > 10 \
                or last["size"] != (img.width(), img.height()):
            return None
        return changed_zone(last["sig"], sig, img.width(), img.height(), last["paras"])

    def _work(self, img, geom, saved=False):
        """خيط خلفي: هل تغيّرت الصورة؟ ← قراءة النص ← فقرات بإحداثيات الطبقة.
        مع مناطق محددة: تُقرأ كل منطقة وحدها ويُتجاهل الباقي (أسرع، ولا تُقرأ أرقام القتال والواجهة)."""
        t_shot = time.time() - (getattr(self, "t_last_cap", None) or (0, 0))[1] / 2.0  # منتصف التصوير
        try:
            rects = region_rects(self.regions, img.width(), img.height())
            whole = len(rects) == 1 and rects[0] == (0, 0, img.width(), img.height())
            parts = [img] if whole else [img.copy(QtCore.QRect(*r)) for r in rects]
            sig = b""
            sw, sh = SCREEN_SIG_SIZE
            for part in parts:  # التغيّر داخل المناطق فقط (حركة خارجها لا تعيد القراءة)
                small = part.scaled(sw, sh, Qt.AspectRatioMode.IgnoreAspectRatio,
                                    Qt.TransformationMode.SmoothTransformation).convertToFormat(
                    QtGui.QImage.Format.Format_Grayscale8)
                bpl = small.bytesPerLine()  # صفوف Qt مبطّنة لمضاعف 4 بايت
                raw = bytes(small.constBits())[:small.sizeInBytes()]
                sig += b"".join(raw[y * bpl:y * bpl + sw] for y in range(sh))
            # لم يتغير شيء ← لا قراءة، إلا كل 6 ثوانٍ احتياطاً (تغيّر دقيق لا يكشفه المصغّر)، وتتباعد إن لم تجد جديداً
            changed = screen_changed(self.sig, sig)
            rolls = self.scroll.on or bool(self.scroll.moves)  # نص يصعد: كل لقطة تصحح مكانه
            wait = self._unread(sig, changed) if whole and self.sig is not None and not rolls else False
            if wait:
                self.main.bridge.ui.emit(lambda: self.apply(geom, None, sig, quiet=wait))
                return
            changed = changed or (whole and bool(self.holding) and spot_changed(self.read_sig, sig, self.holding))
            if not changed and not rolls and time.time() - getattr(self, "t_last_read", 0) < self.reread:
                now = self._relook(img, geom) if sig != self.sig else None
                self.main.bridge.ui.emit(lambda: self.apply(geom, None, sig, look=now))
                return
            self.t_last_read = time.time()
            self.t_shot = t_shot
            self.read_sig = sig
            d = self._dpr(geom)
            sx = (geom["w"] / d) / float(max(1, img.width()))
            sy = (geom["h"] / d) / float(max(1, img.height()))
            out = []
            shown = mac_displays() if self.mac else []
            t_ocr = time.time()
            v6 = self.backend == "rapidocr" and rapid_kind() == "v6"
            zone = self._zone(img, sig) if whole and changed else None
            for (ox, oy, _w, _h), part in zip(rects, parts):
                src = part
                f = 1.0
                # Tesseract يقرأ الخط الصغير أفضل مكبّراً، والمنطقة الصغيرة تُكبَّر لكل المحركات
                if zone:
                    src = part.copy(QtCore.QRect(*zone))
                elif (self.backend in ("tesseract", "winocr") and part.height() < 900) or (
                        not whole and part.height() < 300 and not v6):
                    f = 2.0
                    src = part.scaled(int(part.width() * f), int(part.height() * f), Qt.AspectRatioMode.KeepAspectRatio,
                                      Qt.TransformationMode.SmoothTransformation)
                if not (saved and whole and f == 1.0) or zone:
                    src.save(self.tmp, "PNG", 80)  # ضغط خفيف: المعتاد يأخذ نصف ثانية بملء الشاشة
                paras = self.lang.read(self.tmp, self.backend, lambda ln, above=None: self._cut(src, ln, above))
                if self.mac and whole:
                    paras = [p for p in paras if not in_title_bar(
                        dict(p, x=p["x"] * sx, y=p["y"] * sy, w=p["w"] * sx, h=p["h"] * sy), geom["w"], geom["h"], shown)]
                if self.grab_bg and whole and not zone and gamescope_session():
                    paras = drop_steam_toasts(paras, src.width(), src.height())
                paras = [self._trim(src, self._no_icon(src, p)) for p in paras]
                if zone:
                    paras = zone_merge(self.last["paras"], zone, paras)
                    src = part
                if whole and f == 1.0:
                    self.last = {"sig": sig, "size": (img.width(), img.height()), "paras": paras}
                    self.t_full = self.t_full if zone else time.time()
                if whole:  # المنطقة التي حددها المستخدم تُترجم كما هي
                    logos = [p for p in paras if is_logo(p, paras, src.height())]
                    for p in logos:
                        if p["text"] not in self.logos:
                            self.logos.add(p["text"])
                            screen_log("شعار تُرك كما هو: %s" % p["text"][:60])
                    paras = [p for p in paras if p not in logos]
                kx, ky = part.width() / float(max(1, src.width())), part.height() / float(max(1, src.height()))
                for p in paras:
                    p["look"] = self._look(part, p, kx, ky)
                    if p["look"]:
                        a, b, c, d_ = p["look"]["room"]
                        p["look"].update(room=(a * sx, b * sx, c * sy, d_ * sy), mid=p.get("mid"), cut=p.get("cut"))
                out += [{"src": p["text"], "x": (ox + p["x"] * kx) * sx, "y": (oy + p["y"] * ky) * sy,
                         "w": p["w"] * kx * sx, "h": p["h"] * ky * sy, "lh": p["lh"] * ky * sy, "n": p["n"],
                         "look": p["look"]}
                        for p in paras]
            clamp_rooms(out)
            agree_inks(out)
            self.unit = (max(1.0, geom["w"] / d), max(1.0, geom["h"] / d))
            self.t_last_ocr = time.time() - t_ocr
            self.part_read = zone and 100 * zone[2] * zone[3] // (img.width() * img.height())
            self.main.bridge.ui.emit(lambda: self.apply(geom, out, sig, changed))
        except Exception as e:  # noqa
            self.main.bridge.ui.emit(lambda e=e: (setattr(self, "busy", False), self.fail(e)))
        finally:
            if not self.alive:
                readers_shut()  # توقفت الجلسة أثناء القراءة: لا تبقى عملية القارئ بعدها

    # ---------- العرض والترجمة ----------
    def apply(self, geom, paras, sig, changed=True, look=None, quiet=False):
        self.busy = False
        if not self.alive:
            return
        cap = getattr(self, "t_last_cap", None)
        self.still = 0 if (paras is not None and changed) or quiet or self.holding else self.still + 1
        cost = (sum(cap) if cap else 0.0) + (getattr(self, "t_last_ocr", 0) if paras is not None else 0.0)
        gap = screen_gap(self.timer.interval(), cost, self.still)
        if paras is None and self.typing.unsure():
            gap = min(gap or 250, 250)
        if gap is not None:  # القراءة التالية بعد هذه بمهلة على قدر ما كلّفت
            self.next_at = time.time() + gap / 1000.0
            QtCore.QTimer.singleShot(gap + 5, self.tick)
        if self.mac and self.moved and geom["id"] == self.win["id"] and any(geom[k] != self.win[k] for k in ("w", "h")):
            self.next_at = 0.0
            return  # تغيّر مقاس النافذة أثناء القراءة: المواضع لم تعد صحيحة
        if self.mac:
            self.misses = 0
            self.place(geom)
            self.overlay.mac_front(geom.get("layer", 0))
        elif any(geom[k] != self.win[k] for k in ("w", "h")):
            return  # تغيّر حجم النافذة أثناء القراءة: ننتظر اللقطة القادمة
        self.errors = 0
        if paras is None and self.sig is None:
            return  # تغيّر المقاس أو غابت النافذة بعد هذه اللقطة: لا شيء معروض، فالتالية تُقرأ
        self.sig = sig
        if not self.away:
            self.overlay.set_away(False)
        if paras is None:
            now = time.time()
            if quiet == "typing":
                self.typing.touch(now)
            elif not quiet and self.typing.settle(now):
                self.paras = self.typing.view(self.paras)
                self._track(now)
                self.render()
                return
            if look and look[0] is self.paras:
                self.paras = look[1]
                self.render()
            return
        self.n_ocr += 1
        same = [screen_norm(p["src"]) for p in paras] == [screen_norm(p["src"]) for p in self.paras]
        self.calm = self.calm + 1 if same and changed else 0
        self.reread = min(30, self.reread * 2) if same and not changed else 6
        part = getattr(self, "part_read", None)
        screen_log("قراءة %.2fث%s%s: %d نص" % (
            getattr(self, "t_last_ocr", 0), " (%d%% من الشاشة)" % part if part else "",
            (" (نوافذ %.2fث، تصوير %.2fث)" % cap) if cap else "", len(paras)))
        self._settle(paras)
        now = time.time()
        was, how = self.scroll.on, self.scroll.feed(paras, self.t_shot)
        if self.scroll.on != was:
            screen_log("نص يصعد: %.0f نقطة في الثانية" % self.scroll.speed if self.scroll.on else "توقف النص الصاعد")
        if how:
            self._rolling(how, now)
            return
        self.overlay.set_roll()
        self.paras = self.typing.feed(paras, now, lambda src: self._tr(src) is not None)
        self._track(now)
        self.render()
        if self.typing.unsure() and (gap is None or gap > 250):  # لقطة قريبة تثبته، ولا تُقرأ إن لم يتغير شيء
            self.next_at = now + 0.25
            QtCore.QTimer.singleShot(255, self.tick)

    def _forget(self):
        """لا نص معروض: ما كان على الشاشة لا يُبنى عليه."""
        self.paras, self.holding, self.seen = [], [], []
        self.typing.rows = []
        self.scroll.reset()
        self.overlay.set_roll()

    def _rolling(self, how, now):
        """نص يصعد: العربية معه بسرعته. ونص يمرّره اللاعب بيده: تختفي الترجمة حتى يتوقف."""
        self.next_at = max(self.next_at, now + 0.4)
        QtCore.QTimer.singleShot(405, self.tick)
        if how == "moving":
            self.overlay.set_roll()
            self.paras = []
            self.overlay.set_items([])
            return
        if not self.overlay.roll:
            self.drawn = None
        self.overlay.set_roll(self.scroll.at, self.scroll.t, self.scroll.speed)
        self.paras = self.scroll.view()
        self._track(now)
        self.render()

    def _track(self, now):
        """يطلب ما ثبت من النصوص، ويحفظ أماكنها للقطات التالية."""
        w, h = self.unit

        def part(r):
            return r[0] / w, r[1] / h, r[2] / w, r[3] / h
        rolls = self.scroll.on
        self.holding = [] if rolls else [part(r) for r in self.typing.waiting()]
        here = [] if rolls else [part(text_spot(p)) for p in self.paras]
        self.seen = ([(r, t) for r, t in self.seen if now - t < 60 and r not in here] + [(r, now) for r in here])[-40:]
        wanted = self.scroll.wanted() if rolls else self.typing.wanted()
        self.ctx.look(self.paras, wanted)
        self.prev_keys = {screen_norm(self.ctx.ask(p["src"])) for p in self.paras}  # قبل الطلب: ما غاب عن الشاشة لا يُرسل
        for s in [s for s in self.better if screen_norm(s) not in self.prev_keys]:
            self.memory.put(s, self.better.pop(s))
        if self.refiner:
            for p in self.paras:
                if not p.get("held") and p["src"] not in self.ctx.fixed and self._tr(p["src"]) \
                        and not (self.memory.from_game(p["src"]) or self.memory.from_game(self.ctx.ask(p["src"]))):
                    self.refiner.add(self.ctx.ask(p["src"]), self.ctx.scene())
        for src in wanted:
            ask = self.ctx.ask(src)
            k = screen_norm(ask)
            if self._tr(src) is None and k not in self.inflight and not self._skipped(k):
                self.request(ask)

    def _game_memory(self):
        try:
            tr = game_translations(self.root)
            self.memory.use_game(tr)
            if tr:
                screen_log("من تعريب اللعبة: %d ترجمة جاهزة" % len(tr))
        except Exception as e:  # noqa — بدونها تُترجم من جديد
            screen_log("تعذرت قراءة ترجمات اللعبة: %s" % e)

    def _tr(self, src):
        """ترجمة النص كما هو على هذه الشاشة، أو None."""
        fixed = self.ctx.fixed.get(src) or self.ctx.names.get(src)
        if fixed:
            return fixed
        ask = self.ctx.ask(src)
        tr = self.memory.from_game(src) or known_field(src) or known_item(src) or self.memory.get(ask)  # الخيار كما كتبته اللعبة، قبل صيغة السؤال عنه
        if tr and self.ctx.named(src, tr):
            return self.ctx.names[src]
        if tr and self.ctx.person(src) and not self._skipped(screen_norm(src)):
            return None  # محفوظ بمعنى الكلمة لا اسماً
        return tr and game_sense(ask, tr)

    def _translator(self, service=None):
        """مترجم اللعبة بأسماء متكلميها. service: خدمة التحسين، وبلا اسم = الترجمة أثناء اللعب."""
        c = dict(cfg_for_provider(cfg, service) if service else cfg)
        c["glossary"] = list(c.get("glossary") or []) + self.ctx.terms()
        return (make_translator if service else make_live_translator)(c, self.root)

    def _refined(self, src, tr):
        if self.alive:
            self.better[src] = self.ctx.fit(src, tr)

    def _skipped(self, k):
        t = self.skip.get(k)
        return t is not None and time.time() < t

    def request(self, src):
        k = screen_norm(src)
        self.inflight.add(k)

        t0 = time.time()

        def done(tr, err):
            if tr:
                screen_log("ترجمة %.2fث: %s" % (time.time() - t0, src[:60]))
            self.main.bridge.ui.emit(lambda: self._translated(src, k, tr, err))
        if self.ctx.person(src):
            def name():
                ar = self.main.live.name(src, self.root)
                done(ar, None if ar else "name")
            threading.Thread(target=name, daemon=True).start()
            return
        self.tr.submit(src, done, lambda: self.alive and k in self.prev_keys)

    def _translated(self, src, k, tr, err):
        self.inflight.discard(k)
        if not self.alive:
            return
        if tr and tr.strip() and tr.strip() != src.strip():
            tr = self.ctx.fit(src, tr.strip())
            self.ctx.named(src, tr)
            self.memory.put(src, tr)
            self.n_tr += 1
            if self.refiner:
                self.refiner.add(src, self.ctx.scene())
            self.render()
            return
        if err == "":  # غاب عن الشاشة قبل أن يُرسل: يُطلب إن عاد
            return
        # لم تُترجم (خطأ شبكة، أو بقي النص كما هو مثل اسم): لا نعيد طلبها مع كل لقطة
        self.skip[k] = time.time() + (20 if err else 3600)
        if err and err != "name":
            self.last_err = err = friendly_error(err)
            self.overlay.flash("⚠ " + err[:120], 5000)

    def render(self):
        items = []
        pending = 0
        for p in self.paras:
            tr = None if p.get("held") else self._tr(p["src"])
            if not tr and p.get("say"):  # ما كان معروضاً هنا يبقى حتى تصل ترجمة النص الأطول
                tr = self._tr(p["say"])
            if tr:
                items.append((p["x"], p["y"], p["w"], p["h"], p["lh"], p["n"], tr, p.get("look")))
            elif not p.get("held"):
                pending += 1
        if self.scroll.on:
            key = [(it[6], it[1], it[3]) for it in items]
            if key == self.drawn:
                return
            self.drawn = key
        self.overlay.set_items(items)
        if pending and self.inflight:
            self.overlay.flash("يترجم %d…" % pending, 1500)

    def fail(self, e):
        if not self.alive:
            return
        msg = str(e)
        if "NEED_TESSERACT" in msg:
            self.end("NEED_TESSERACT")
            return
        if "NO_WIN_LANG" in msg:
            self.end("NO_WIN_LANG")
            return
        self.errors += 1
        self.last_err = msg
        if not self.away:
            self.overlay.set_away(False)  # الخطأ يُعرض في الطبقة نفسها
        if self.errors <= 3 or self.errors >= 6:  # الأخطاء تظهر في الطبقة فقط، وقد لا تظهر الطبقة نفسها: نسجّلها
            screen_log("خطأ (%d): %s" % (self.errors, msg[:300]))
        self.overlay.flash("⚠ " + msg[:140], 5000)
        if self.errors >= 6:
            self.end("توقفت ترجمة الشاشة بعد أخطاء متكررة: " + msg[:200])


def screen_hotkey_text(seq=None):
    s = seq or cfg.get("screen_hotkey") or SCREEN_HOTKEY_DEFAULT
    try:
        return QtGui.QKeySequence(s).toString(QtGui.QKeySequence.SequenceFormat.NativeText) or s
    except Exception:  # noqa
        return s


class RegionCanvas(QtWidgets.QWidget):
    """لقطة نافذة اللعبة مغمّقة: تسحب عليها حتى 3 مستطيلات (الفأرة أو اللمس). المناطق نسباً من الصورة (0..1)."""
    changed = QtCore.Signal()

    def __init__(self, img, regions=(), parent=None):
        super().__init__(parent)
        self.img = img
        self.regions = [list(r) for r in regions][:SCREEN_REGIONS_MAX]
        self.drag = None
        self.setObjectName("regionCanvas")
        self.setMinimumSize(480, 270)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)

    def sizeHint(self):
        return QtCore.QSize(960, int(960 * self.img.height() / max(1, self.img.width())))

    def heightForWidth(self, w):
        return int(w * self.img.height() / max(1, self.img.width()))

    def _box(self):
        """مكان الصورة داخل العنصر (تحافظ على نسبتها)."""
        iw, ih = self.img.width(), self.img.height()
        s = min(self.width() / max(1, iw), self.height() / max(1, ih))
        w, h = iw * s, ih * s
        return QtCore.QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def _frac(self, pos):
        b = self._box()
        return (min(1.0, max(0.0, (pos.x() - b.x()) / max(1.0, b.width()))),
                min(1.0, max(0.0, (pos.y() - b.y()) / max(1.0, b.height()))))

    def _rect(self, r):
        b = self._box()
        return QtCore.QRectF(b.x() + r[0] * b.width(), b.y() + r[1] * b.height(), r[2] * b.width(), r[3] * b.height())

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.drag = (self._frac(e.position()), self._frac(e.position()))
            self.update()

    def mouseMoveEvent(self, e):
        if self.drag:
            self.drag = (self.drag[0], self._frac(e.position()))
            self.update()

    def mouseReleaseEvent(self, e):
        if not self.drag:
            return
        (x0, y0), (x1, y1) = self.drag
        self.drag = None
        r = [min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)]
        if r[2] > 0.02 and r[3] > 0.02:
            if len(self.regions) >= SCREEN_REGIONS_MAX:
                self.regions.pop(0)  # الرابعة تحل محل الأقدم
            self.regions.append(r)
            self.changed.emit()
        self.update()

    def clear(self):
        self.regions = []
        self.changed.emit()
        self.update()

    def paintEvent(self, ev):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        b = self._box()
        p.drawImage(b, self.img)
        dim = QtGui.QPainterPath()
        dim.addRect(b)
        rs = [self._rect(r) for r in self.regions]
        if self.drag:
            (x0, y0), (x1, y1) = self.drag
            rs.append(self._rect([min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)]))
        for r in rs:
            hole = QtGui.QPainterPath()
            hole.addRect(r)
            dim = dim.subtracted(hole)
        p.fillPath(dim, QtGui.QColor(0, 0, 0, 150))
        acc = QtGui.QColor(colors.get("accent", "#E0BC72"))
        for i, r in enumerate(rs):
            p.setPen(QtGui.QPen(acc, 2.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(r)
            if i < len(self.regions):
                tag = QtCore.QRectF(r.x(), r.y() - 22 if r.y() > b.y() + 24 else r.y(), 26, 22)
                p.setBrush(acc)
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRoundedRect(tag, 6, 6)
                p.setPen(QtGui.QColor(colors.get("on_accent", "#111")))
                p.drawText(tag, Qt.AlignmentFlag.AlignCenter, str(i + 1))
        if not self.regions and not self.drag:
            p.setPen(QtGui.QColor("#FFFFFF"))
            f = p.font()
            f.setPointSize(f.pointSize() + 3)
            f.setWeight(QtGui.QFont.Weight.DemiBold)
            p.setFont(f)
            p.drawText(b, Qt.AlignmentFlag.AlignCenter, "اسحب لتحديد منطقة الترجمة (حتى %d)" % SCREEN_REGIONS_MAX)
