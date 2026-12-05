# @arabizer-part indent=4
# ---------------------------------------------------------------
# ترجمة الشاشة: طبقة شفافة فوق نافذة اللعبة تعرض العربية مكان النص الأصلي
# (القراءة والذاكرة والنوافذ في screen/screen_core.py)
# ---------------------------------------------------------------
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
        self.alpha = 0.9
        self.status = ""
        self.status_until = 0.0
        self.native_done = False
        self.excluded = False
        self._st = QtCore.QTimer(self)
        self._st.setSingleShot(True)
        self._st.timeout.connect(self.update)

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
                x11_overlay_window(wid)
        except Exception as e:  # noqa — الطبقة تعمل بدونه، فقط قد لا تظهر فوق ملء الشاشة
            print("overlay native:", e)
        return self.excluded

    def mac_front(self):
        """الماك: نعيد الطبقة للأمام (اللعبة بملء الشاشة قد تغطيها بعد تبديل المساحات)."""
        if self.native_done and QtGui.QGuiApplication.platformName() == "cocoa":
            try:
                mac_overlay_window(int(self.winId()), front_only=True)
            except Exception:  # noqa
                pass

    def flash(self, text, ms=3500):
        self.status = text or ""
        self.status_until = time.time() + ms / 1000.0
        self._st.start(ms + 50)
        self.update()

    def set_items(self, items):
        """items: [(x, y, w, h, lh, n, text)] بإحداثيات الطبقة."""
        out = []
        W, H = max(1, self.width()), max(1, self.height())
        base = QtGui.QFont(QtWidgets.QApplication.font())
        base.setBold(True)
        for x, y, w, h, lh, n, text in items:
            pad = max(3.0, lh * 0.16)
            r = QtCore.QRectF(x - pad, y - pad, w + 2 * pad, h + 2 * pad)
            short = n == 1 and len(text) < 40
            flags = int((Qt.AlignmentFlag.AlignHCenter if short else Qt.AlignmentFlag.AlignRight)
                        | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap)
            size = max(11, min(int(lh * 0.82), 44))
            f = QtGui.QFont(base)
            need = None
            while True:
                f.setPixelSize(size)
                br = QtGui.QFontMetricsF(f).boundingRect(QtCore.QRectF(0, 0, max(10.0, r.width() - 2 * pad), 1e5),
                                                         flags, text)
                need = br.height() + 2 * pad
                if need <= r.height() + lh * 0.25 or size <= 11:
                    break
                size -= 1
            if need > r.height():
                r.setHeight(need)  # العربية أطول من المساحة: الصندوق يمتد للأسفل
            if r.bottom() > H:
                r.moveBottom(H)
            if r.top() < 0:
                r.moveTop(0)
            if r.right() > W:
                r.moveRight(W)
            if r.left() < 0:
                r.moveLeft(0)
            out.append({"rect": r, "pad": pad, "font": QtGui.QFont(f), "flags": flags, "text": text})
        self.items = out
        self.update()

    def paintEvent(self, ev):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QtGui.QPainter.RenderHint.TextAntialiasing)
        bg = QtGui.QColor(12, 14, 20, int(255 * max(0.3, min(1.0, self.alpha))))
        for it in self.items:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bg)
            p.drawRoundedRect(it["rect"], 6, 6)
            p.setFont(it["font"])
            p.setPen(QtGui.QColor(255, 255, 255))
            pd = it["pad"]
            p.drawText(it["rect"].adjusted(pd, pd * 0.5, -pd, -pd * 0.5), it["flags"], it["text"])
        if self.status and time.time() < self.status_until:
            f = QtGui.QFont(QtWidgets.QApplication.font())
            f.setPixelSize(13)
            f.setBold(True)
            p.setFont(f)
            fm = QtGui.QFontMetricsF(f)
            t = "ع  " + self.status
            tw = min(fm.horizontalAdvance(t) + 24, self.width() - 16)
            r = QtCore.QRectF(self.width() - tw - 10, 10, tw, 28)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QtGui.QColor(20, 24, 32, 225))
            p.drawRoundedRect(r, 14, 14)
            p.setPen(QtGui.QColor(127, 227, 201))
            p.drawText(r.adjusted(12, 0, -12, 0), int(Qt.AlignmentFlag.AlignCenter), fm.elidedText(
                t, Qt.TextElideMode.ElideLeft, r.width() - 24))
        p.end()


class ScreenSession(QtCore.QObject):
    """جلسة ترجمة شاشة لنافذة واحدة: تتبع مكانها، تصوّرها دورياً، تقرأ النص في الخلفية،
    تترجم ما لم يُترجم من قبل (مع الذاكرة) وتعرضه في الطبقة."""

    def __init__(self, main, win, root=None, backend=None, grab=None, tr_fn=None, on_end=None):
        super().__init__(main)
        self.main = main
        self.win = dict(win)
        self.root = root
        self.backend = backend or screen_backend()[0]
        self.src_lang = (cfg.get("source_lang") or "auto").strip() or "auto"
        self.memory = ScreenMemory(screen_mem_key(root, win))
        self.tr_fn = tr_fn or (lambda t: main.live.translate(t, "none", 90))
        self.grab = grab
        self.on_end = on_end
        self.mac = sys.platform == "darwin" and grab is None and int(win.get("id") or 0) > 0
        self.overlay = ScreenOverlay()
        try:
            self.overlay.alpha = float(cfg.get("screen_alpha", 0.9))
        except (TypeError, ValueError):
            pass
        self.paras = []        # آخر فقرات مقروءة بإحداثيات الطبقة
        self.prev_keys = set()
        self.inflight = set()
        self.skip = {}         # نص فشلت ترجمته (أو بقي كما هو) ← وقت إعادة المحاولة
        self.sig = None
        self.busy = False
        self.alive = True
        self.misses = 0
        self.errors = 0
        self.n_ocr = 0
        self.n_tr = 0
        self.last_err = ""
        self.tmp = os.path.join(SCREEN_DIR, "shot_%d.png" % os.getpid())
        import concurrent.futures
        # كل نصوص اللقطة تدخل دفعة الترجمة نفسها (لا تنتظر في طابور: كان النص الأخير يتأخر 15 ثانية)
        self.pool = concurrent.futures.ThreadPoolExecutor(max_workers=12)
        self.timer = QtCore.QTimer(self)
        self.timer.setInterval(max(400, int(cfg.get("screen_interval") or 1200)))
        self.timer.timeout.connect(self.tick)
        self.follow = QtCore.QTimer(self)
        self.follow.setInterval(300)
        self.follow.timeout.connect(self.follow_window)

    # ---------- التشغيل والإيقاف ----------
    def start(self):
        os.makedirs(SCREEN_DIR, exist_ok=True)
        prov = cfg.get("provider") or "google"
        if is_ai_provider(prov) and cfg.get("live_fast", True):
            prov = cfg.get("live_fast_provider", "google") + " (بدل %s أثناء اللعب)" % prov
        screen_log("— بدء: %s | قراءة: %s | الترجمة: %s | لغة: %s" % (
            window_label(self.win), self.backend, prov, self.src_lang))
        self.place(self.win)
        self.accessory = False
        if QtGui.QGuiApplication.platformName() == "cocoa":
            # قبل عرض الطبقة: تطبيق مساعد يُسمح له بالظهور فوق لعبة بملء الشاشة
            self.accessory = mac_accessory_mode(True)
        self.overlay.show()
        self.overlay.native_setup()
        self.overlay.raise_()
        self.overlay.flash("ترجمة الشاشة تعمل — %s للإيقاف" % screen_hotkey_text(), 4000)
        self.timer.start()
        if not self.mac and self.grab is None:
            self.follow.start()
        QtCore.QTimer.singleShot(60, self.tick)

    def stop(self):
        if not self.alive:
            return
        self.alive = False
        self.timer.stop()
        self.follow.stop()
        try:
            self.pool.shutdown(wait=False)
        except Exception:  # noqa
            pass
        self.memory.save()
        try:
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
        self.stop()
        if self.on_end:
            self.on_end(self, msg)

    # ---------- مكان النافذة ----------
    def _dpr(self):
        if self.mac:
            return 1.0  # الماك يعطي النقاط مباشرة
        try:
            scr = QtGui.QGuiApplication.primaryScreen()
            return float(scr.devicePixelRatio()) or 1.0
        except Exception:  # noqa
            return 1.0

    def geom_rect(self, w):
        d = self._dpr()
        return QtCore.QRect(int(round(w["x"] / d)), int(round(w["y"] / d)), max(1, int(round(w["w"] / d))),
                            max(1, int(round(w["h"] / d))))

    def place(self, w):
        r = self.geom_rect(w)
        if r != self.overlay.geometry():
            same_size = r.size() == self.overlay.size()
            self.overlay.setGeometry(r)
            if not same_size:
                self.paras = []  # تغيّر الحجم: المواضع القديمة لم تعد صحيحة
                self.sig = None
                self.overlay.set_items([])
        for k in ("x", "y", "w", "h"):
            self.win[k] = w[k]

    def follow_window(self):
        if not self.alive:
            return
        try:
            w = window_by_id(self.win["id"])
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
        sg = scr.geometry()
        hide = not self.overlay.excluded
        if hide:  # التصوير من الشاشة نفسها: نخفي الطبقة لحظة كي لا نقرأ ترجمتنا
            self.overlay.setWindowOpacity(0.0)
            QtWidgets.QApplication.processEvents()
        try:
            return scr.grabWindow(0, r.x() - sg.x(), r.y() - sg.y(), r.width(), r.height()).toImage()
        finally:
            if hide:
                self.overlay.setWindowOpacity(1.0)

    def tick(self):
        if not self.alive or self.busy:
            return
        self.busy = True
        geom = dict(self.win)
        if self.mac:
            threading.Thread(target=self._work_mac, daemon=True).start()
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

    def _work_mac(self):
        try:
            t0 = time.time()
            w = window_by_id(self.win["id"])
            if not w:
                self.main.bridge.ui.emit(lambda: self._mac_missing())
                return
            t1 = time.time()
            mac_capture(w["id"], self.tmp)
            self.t_last_cap = (t1 - t0, time.time() - t1)
            img = QtGui.QImage(self.tmp)
            if img.isNull():
                raise RuntimeError("صورة النافذة فارغة")
            self._work(img, w, saved=True)
        except Exception as e:  # noqa
            self.main.bridge.ui.emit(lambda e=e: (setattr(self, "busy", False), self.fail(e)))

    def _mac_missing(self):
        self.busy = False
        self.misses += 1
        if self.misses >= 3:
            self.end("أُغلقت نافذة اللعبة — توقفت ترجمة الشاشة")

    def _work(self, img, geom, saved=False):
        """خيط خلفي: هل تغيّرت الصورة؟ ← قراءة النص ← فقرات بإحداثيات الطبقة."""
        try:
            small = img.scaled(64, 36, Qt.AspectRatioMode.IgnoreAspectRatio,
                               Qt.TransformationMode.SmoothTransformation).convertToFormat(
                QtGui.QImage.Format.Format_Grayscale8)
            sig = bytes(small.constBits())[:small.sizeInBytes()]
            old = self.sig
            if old is not None and len(old) == len(sig) and \
                    sum(abs(a - b) for a, b in zip(old, sig)) / float(len(sig)) < 1.2:
                self.main.bridge.ui.emit(lambda: self.apply(geom, None, sig))  # لم يتغير شيء
                return
            src = img
            if self.backend in ("tesseract", "winocr") and img.height() < 900:  # Tesseract يقرأ الخط الصغير أفضل مكبّراً
                src = img.scaled(img.width() * 2, img.height() * 2, Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
                saved = False
            if not saved:
                src.save(self.tmp, "PNG")
            t_ocr = time.time()
            paras = ocr_image(self.tmp, self.backend, self.src_lang)
            self.t_last_ocr = time.time() - t_ocr
            d = 1.0 if self.mac else self._dpr()
            sx = (geom["w"] / d) / float(max(1, src.width()))
            sy = (geom["h"] / d) / float(max(1, src.height()))
            out = [{"src": p["text"], "x": p["x"] * sx, "y": p["y"] * sy, "w": p["w"] * sx, "h": p["h"] * sy,
                    "lh": p["lh"] * sy, "n": p["n"]} for p in paras]
            self.main.bridge.ui.emit(lambda: self.apply(geom, out, sig))
        except Exception as e:  # noqa
            self.main.bridge.ui.emit(lambda e=e: (setattr(self, "busy", False), self.fail(e)))

    # ---------- العرض والترجمة ----------
    def apply(self, geom, paras, sig):
        self.busy = False
        if not self.alive:
            return
        gap = {700: 60, 1200: 250}.get(self.timer.interval())
        if gap is not None:  # القراءة التالية مباشرة بعد انتهاء هذه (المؤقت حدٌّ أقصى فقط)
            QtCore.QTimer.singleShot(gap, self.tick)
        if self.mac:
            self.misses = 0
            self.place(geom)
            self.overlay.mac_front()
        elif any(geom[k] != self.win[k] for k in ("w", "h")):
            return  # تغيّر حجم النافذة أثناء القراءة: ننتظر اللقطة القادمة
        self.errors = 0
        self.sig = sig
        if paras is None:
            return
        self.n_ocr += 1
        cap = getattr(self, "t_last_cap", None)
        screen_log("قراءة %.2fث%s: %d نص" % (getattr(self, "t_last_ocr", 0), (" (نوافذ %.2fث، تصوير %.2fث)" % cap)
                                              if cap else "", len(paras)))
        keys = set()
        for p in paras:
            k = screen_norm(p["src"])
            keys.add(k)
            if self.memory.get(p["src"]) is None and k not in self.inflight and not self._skipped(k):
                self.request(p["src"])  # فوراً من أول قراءة
        self.prev_keys = keys
        self.paras = paras
        self.render()

    def _skipped(self, k):
        t = self.skip.get(k)
        return t is not None and time.time() < t

    def request(self, src):
        k = screen_norm(src)
        self.inflight.add(k)

        t0 = time.time()

        def job():
            tr, err = None, None
            try:
                tr = self.tr_fn(src)
                screen_log("ترجمة %.2fث: %s" % (time.time() - t0, src[:60]))
            except Exception as e:  # noqa
                err = friendly_error(e)
            self.main.bridge.ui.emit(lambda: self._translated(src, k, tr, err))
        try:
            self.pool.submit(job)
        except RuntimeError:  # الجلسة أُغلقت
            self.inflight.discard(k)

    def _translated(self, src, k, tr, err):
        self.inflight.discard(k)
        if not self.alive:
            return
        if tr and tr.strip() and tr.strip() != src.strip():
            self.memory.put(src, tr.strip())
            self.n_tr += 1
            self.render()
            return
        # لم تُترجم (خطأ شبكة، أو بقي النص كما هو مثل اسم): لا نعيد طلبها مع كل لقطة
        self.skip[k] = time.time() + (60 if err else 3600)
        if err:
            self.last_err = err
            self.overlay.flash("⚠ " + err[:120], 5000)

    def render(self):
        items = []
        pending = 0
        for p in self.paras:
            tr = self.memory.get(p["src"])
            if tr:
                items.append((p["x"], p["y"], p["w"], p["h"], p["lh"], p["n"], tr))
            else:
                pending += 1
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
        self.overlay.flash("⚠ " + msg[:140], 5000)
        if self.errors >= 6:
            self.end("توقفت ترجمة الشاشة بعد أخطاء متكررة: " + msg[:200])


def screen_hotkey_text(seq=None):
    s = seq or cfg.get("screen_hotkey") or SCREEN_HOTKEY_DEFAULT
    try:
        return QtGui.QKeySequence(s).toString(QtGui.QKeySequence.SequenceFormat.NativeText) or s
    except Exception:  # noqa
        return s
