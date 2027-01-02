# @arabizer-part indent=4
# ---------------------------------------------------------------
# يد التحكم (ستيم دك / إكس بوكس / بلايستيشن على لينكس): التنقل بالأزرار بدل الفأرة
# نقرأ /dev/input/js* مباشرة (بدون مكتبات)، ونحوّل الأزرار إلى تنقل مكاني بين عناصر الواجهة.
# ---------------------------------------------------------------
class PadReader(QtCore.QObject):
    """يد التحكم على كل المنصات بأسماء موحّدة (a b x y lb rb back start، والمحاور lx ly rx ry dx dy):
        1) SDL2 (ماك/ويندوز/لينكس) من حزمة pysdl2-dll — تُثبَّت تلقائياً أول مرة.
        2) احتياط بلا مكتبات: لينكس /dev/input/js* (ستيم دك)، ويندوز XInput."""
    button = Signal(str, bool)
    axis = Signal(str, float)
    JS_BTN = {0: "a", 1: "b", 2: "x", 3: "y", 4: "lb", 5: "rb", 6: "back", 7: "start"}
    JS_AX = {0: "lx", 1: "ly", 3: "rx", 4: "ry", 6: "dx", 7: "dy"}
    SDL_BTN = {0: "a", 1: "b", 2: "x", 3: "y", 4: "back", 6: "start", 9: "lb", 10: "rb"}
    SDL_DPAD = {11: ("dy", -1), 12: ("dy", 1), 13: ("dx", -1), 14: ("dx", 1)}
    SDL_AX = {0: "lx", 1: "ly", 2: "rx", 3: "ry"}
    SDL_TRIG = {4: "lt", 5: "rt"}  # الزنادان L2 وR2: يُقرآن كزرين (مضغوط بعد نصف الضغطة)
    JS_TRIG = {2: "lt", 5: "rt"}

    def __init__(self):
        super().__init__()
        self.sdl = None
        self.ctrls = {}
        self.state = {}
        self.js_open = {}
        self.xi = None
        self.poll = QtCore.QTimer(self)
        self.poll.setInterval(16)
        self.poll.timeout.connect(self._poll)
        if not self._sdl_init():
            threading.Thread(target=self._sdl_install, daemon=True).start()
            self._fallback()

    # ---------- SDL2 ----------
    def _sdl_lib(self):
        import ctypes
        try:
            import sdl2dll  # noqa
            d = sdl2dll.get_dllpath()
            for n in os.listdir(d):
                if re.match(r"(lib)?SDL2(-2\.0)?\.(dll|dylib|so)", n) or n.startswith("libSDL2-2.0.so"):
                    return ctypes.CDLL(os.path.join(d, n))
        except Exception:  # noqa
            pass
        import ctypes.util
        for n in ("SDL2", "SDL2-2.0"):
            p = ctypes.util.find_library(n)
            if p:
                try:
                    return ctypes.CDLL(p)
                except OSError:
                    pass
        for p in ("libSDL2-2.0.so.0", "/usr/lib/libSDL2-2.0.so.0", "/usr/lib/x86_64-linux-gnu/libSDL2-2.0.so.0"):
            try:
                return ctypes.CDLL(p)
            except OSError:
                pass
        return None

    def _sdl_init(self):
        import ctypes
        lib = self._sdl_lib()
        if lib is None:
            return False
        try:
            lib.SDL_SetHint(b"SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", b"1")
            if lib.SDL_Init(0x2000 | 0x200) != 0:  # GAMECONTROLLER | JOYSTICK
                return False
            lib.SDL_GameControllerOpen.restype = ctypes.c_void_p
            lib.SDL_GameControllerGetAxis.restype = ctypes.c_int16
            lib.SDL_GameControllerGetAxis.argtypes = [ctypes.c_void_p, ctypes.c_int]
            lib.SDL_GameControllerGetButton.restype = ctypes.c_uint8
            lib.SDL_GameControllerGetButton.argtypes = [ctypes.c_void_p, ctypes.c_int]
            lib.SDL_GameControllerGetAttached.argtypes = [ctypes.c_void_p]
            lib.SDL_GameControllerClose.argtypes = [ctypes.c_void_p]
        except Exception:  # noqa
            return False
        self.sdl = lib
        self.n_scan = 0
        self.poll.start()
        return True

    def _sdl_install(self):
        """تثبيت مكتبة يد التحكم مرة واحدة في الخلفية، ثم تفعيلها دون إعادة تشغيل."""
        import subprocess
        try:
            r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check",
                                "pysdl2-dll"], capture_output=True, timeout=600)
            if r.returncode == 0:
                QtCore.QTimer.singleShot(0, self._after_install)
        except Exception:  # noqa
            pass

    def _after_install(self):
        if self.sdl is None and self._sdl_init():
            self.xi = None  # SDL أشمل من الاحتياط

    def _sdl_poll(self):
        lib = self.sdl
        self.n_scan = (self.n_scan + 1) % 60
        if self.n_scan == 0 or not self.ctrls:  # يد جديدة أو انفصلت
            lib.SDL_GameControllerUpdate()
            for k, c in list(self.ctrls.items()):
                if not lib.SDL_GameControllerGetAttached(c):
                    lib.SDL_GameControllerClose(c)
                    del self.ctrls[k]
            if not self.ctrls:
                for i in range(lib.SDL_NumJoysticks()):
                    if lib.SDL_IsGameController(i):
                        c = lib.SDL_GameControllerOpen(i)
                        if c:
                            self.ctrls[i] = c
        lib.SDL_GameControllerUpdate()
        btn, ax = {}, {"dx": 0.0, "dy": 0.0}
        for c in self.ctrls.values():
            for i, nm in self.SDL_BTN.items():
                btn[nm] = btn.get(nm) or bool(lib.SDL_GameControllerGetButton(c, i))
            for i, (nm, d) in self.SDL_DPAD.items():
                if lib.SDL_GameControllerGetButton(c, i):
                    ax[nm] = float(d)
            for i, nm in self.SDL_AX.items():
                v = lib.SDL_GameControllerGetAxis(c, i) / 32767.0
                if abs(v) > abs(ax.get(nm, 0.0)):
                    ax[nm] = v
            for i, nm in self.SDL_TRIG.items():
                btn[nm] = btn.get(nm) or lib.SDL_GameControllerGetAxis(c, i) > 16000
        self._emit(btn, ax)

    # ---------- الاحتياط ----------
    def _fallback(self):
        if sys.platform.startswith("linux"):
            threading.Thread(target=self._js_scan, daemon=True).start()
        elif os.name == "nt":
            import ctypes
            for n in ("xinput1_4", "xinput1_3", "xinput9_1_0"):
                try:
                    self.xi = getattr(ctypes.windll, n)
                    break
                except OSError:
                    pass
            if self.xi is not None:
                self.poll.start()

    def _xi_poll(self):
        import ctypes

        class GP(ctypes.Structure):
            _fields_ = [("wButtons", ctypes.c_ushort), ("bLT", ctypes.c_ubyte), ("bRT", ctypes.c_ubyte),
                        ("lx", ctypes.c_short), ("ly", ctypes.c_short), ("rx", ctypes.c_short), ("ry", ctypes.c_short)]

        class ST(ctypes.Structure):
            _fields_ = [("dwPacketNumber", ctypes.c_uint), ("gp", GP)]
        btn, ax = {}, {"dx": 0.0, "dy": 0.0}
        for i in range(4):
            st = ST()
            if self.xi.XInputGetState(i, ctypes.byref(st)) != 0:
                continue
            b = st.gp.wButtons
            for bit, nm in ((0x1000, "a"), (0x2000, "b"), (0x4000, "x"), (0x8000, "y"), (0x100, "lb"),
                            (0x200, "rb"), (0x20, "back"), (0x10, "start")):
                btn[nm] = btn.get(nm) or bool(b & bit)
            btn["lt"] = btn.get("lt") or st.gp.bLT > 128
            btn["rt"] = btn.get("rt") or st.gp.bRT > 128
            if b & 0x1:
                ax["dy"] = -1.0
            if b & 0x2:
                ax["dy"] = 1.0
            if b & 0x4:
                ax["dx"] = -1.0
            if b & 0x8:
                ax["dx"] = 1.0
            for nm, v, inv in (("lx", st.gp.lx, 1), ("ly", st.gp.ly, -1), ("rx", st.gp.rx, 1), ("ry", st.gp.ry, -1)):
                v = inv * v / 32767.0
                if abs(v) > abs(ax.get(nm, 0.0)):
                    ax[nm] = v
        self._emit(btn, ax)

    def _js_scan(self):
        import glob
        while self.sdl is None:
            for dev in glob.glob("/dev/input/js*"):
                if dev not in self.js_open:
                    try:
                        fd = os.open(dev, os.O_RDONLY)
                    except OSError:
                        continue
                    self.js_open[dev] = fd
                    threading.Thread(target=self._js_read, args=(dev, fd), daemon=True).start()
            time.sleep(3)

    def _js_read(self, dev, fd):
        import struct
        try:
            while self.sdl is None:
                ev = os.read(fd, 8)
                if len(ev) < 8:
                    break
                _t, val, typ, num = struct.unpack("IhBB", ev)
                if typ & 0x80:
                    continue
                if typ & 0x01 and num in self.JS_BTN:
                    self.button.emit(self.JS_BTN[num], bool(val))
                elif typ & 0x02 and num in self.JS_TRIG:  # الزناد يبدأ من ‎-32767‎ (متروك)
                    nm, down = self.JS_TRIG[num], val > 0
                    if self.state.get(nm, False) != down:
                        self.state[nm] = down
                        self.button.emit(nm, down)
                elif typ & 0x02 and num in self.JS_AX:
                    self.axis.emit(self.JS_AX[num], val / 32767.0)
        except OSError:
            pass
        finally:
            try:
                os.close(fd)
            except OSError:
                pass
            self.js_open.pop(dev, None)

    # ---------- إرسال التغييرات فقط ----------
    def _poll(self):
        try:
            if self.sdl is not None:
                self._sdl_poll()
            elif self.xi is not None:
                self._xi_poll()
        except Exception as ex:  # noqa
            print("pad:", ex)
            self.poll.stop()

    def _emit(self, btn, ax):
        for nm, v in btn.items():
            if self.state.get(nm, False) != v:
                self.state[nm] = v
                self.button.emit(nm, v)
        for nm, v in ax.items():
            old = self.state.get("ax_" + nm, 0.0)
            if abs(old - v) > 0.08 or (v == 0.0 and old != 0.0):
                self.state["ax_" + nm] = v
                self.axis.emit(nm, v)

class Osk(QtWidgets.QWidget):
    """لوحة مفاتيح على الشاشة (عربي/إنجليزي) تعمل بيد التحكم واللمس والفأرة، بترتيب لوحة المفاتيح المعتاد
    (العربية 101 وQWERTY)، وأزرارها كلوحة مفاتيح ستيم دك: A يكتب، X يحذف، Y مسافة، B يغلقها، ☰ إدخال،
    وL1 يبدّل اللغة (ستيم: R2 إدخال وزر الكرة الأرضية للغة، ونحن لا نقرأ الزنادين)."""
    # العربية 101: ذ يسار 1، و«لا» زر واحد بين ر وى
    AR = [["ذ", "1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
          list("ضصثقفغعهخحجد"),
          list("شسيبلاتنمكط"),
          ["ئ", "ء", "ؤ", "ر", "لا", "ى", "ة", "و", "ز", "ظ"]]
    EN = [list("1234567890"), list("qwertyuiop"), list("asdfghjkl"), list("zxcvbnm") + [",", ".", "-"]]
    # طبقة Shift في العربية 101: الهمزات والحركات وعلامات الترقيم
    AR_SHIFT = {"ذ": "ّ", "1": "!", "2": "@", "3": "#", "4": "$", "5": "%", "6": "^", "7": "&", "8": "*",
                "9": "(", "0": ")", "ض": "َ", "ص": "ً", "ث": "ُ", "ق": "ٌ", "ف": "لإ", "غ": "إ", "ع": "‘",
                "ه": "÷", "خ": "×", "ح": "؛", "ج": "<", "د": ">", "ش": "ِ", "س": "ٍ", "ي": "]", "ب": "[",
                "ا": "أ", "ل": "لأ", "ت": "ـ", "ن": "،", "م": "/", "ك": ":", "ط": "\"", "ئ": "~", "ء": "ْ",
                "ؤ": "}", "ر": "{", "لا": "لآ", "ى": "آ", "ة": "’", "و": ",", "ز": ".", "ظ": "؟"}

    def __init__(self, main):
        super().__init__(main.centralWidget())
        self.main = main
        self.target = None
        self.lang = "ar" if not cfg.get("osk_lang") else cfg.get("osk_lang")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setStyleSheet("Osk{background:transparent;}")  # كستيم دك: تطلع من الأسفل بلا تعتيم الشاشة
        self.panel = QtWidgets.QFrame(self)
        self.panel.setObjectName("oskPanel")
        self.pl = QtWidgets.QVBoxLayout(self.panel)
        self.pl.setContentsMargins(22, 18, 22, 18)
        self.pl.setSpacing(10)
        self.echo = QtWidgets.QLineEdit()
        self.echo.setObjectName("oskEcho")
        self.echo.setReadOnly(True)
        self.echo.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.pl.addWidget(self.echo)
        self.grid = QtWidgets.QWidget()
        # كلوحة ستيم دك (وكل لوحة مفاتيح): مواضع الأزرار كاللوحة الحقيقية من اليسار لليمين، ض أعلى اليسار.
        # البرنامج كله من اليمين لليسار، فكانت اللوحة معكوسة (ض يميناً، وا قبل ل)
        self.grid.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.gl = QtWidgets.QVBoxLayout(self.grid)
        self.gl.setContentsMargins(0, 0, 0, 0)
        self.gl.setSpacing(8)
        self.pl.addWidget(self.grid)
        hint = QtWidgets.QLabel("Ⓐ كتابة   Ⓧ حذف   Ⓨ مسافة   R2 إدخال   L2 Shift ما دام مضغوطاً   L1 اللغة   Ⓑ إخفاء")
        hint.setObjectName("muted")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pl.addWidget(hint)
        self.rows, self.r, self.c = [], 1, 0
        self.shift = False
        self.build()
        self.hide()

    def build(self):
        while self.gl.count():
            it = self.gl.takeAt(0)
            w = it.widget()
            if it.layout() is not None:
                while it.layout().count():
                    x = it.layout().takeAt(0).widget()
                    if x is not None:
                        x.deleteLater()
            if w is not None:
                w.deleteLater()
        self.rows = []
        keys = self.AR if self.lang == "ar" else self.EN
        if self.shift:
            keys = [[(k.upper() if self.lang == "en" else self.AR_SHIFT.get(k, k)) for k in row] for row in keys]
        # كلوحة ستيم دك: الأزرار الخاصة داخل صفوف الحروف (⌫ آخر صف الأرقام، ↵ آخر الصف الثالث، ⇧ طرفا الرابع)،
        # وصف أخير للغة والمسافة والإخفاء. الصفوف تملأ عرض الشاشة، والخاص أعرض من الحرف
        special = {0: (None, ("⌫  Ⓧ", self.backspace, 3)), 2: (None, ("↵  R2", self.enter, 4)),
                   3: (("⇧  L2", self.toggle_shift, 3), ("⇧", self.toggle_shift, 3))}
        for i, row in enumerate(keys):
            hl = QtWidgets.QHBoxLayout()
            hl.setSpacing(8)
            btns = []
            first, last = special.get(i, (None, None))
            items = ([first] if first else []) + [(ch, None, 2) for ch in row] + ([last] if last else [])
            for t, fn, st in items:
                if fn is None:
                    b = self._key(t, lambda _=False, ch=t: self.type_(ch))
                else:
                    b = self._key(t, lambda _=False, fn=fn: fn())
                    b.setProperty("special", True)
                    if fn == self.toggle_shift and self.shift:
                        b.setProperty("on", True)
                btns.append(b)
                hl.addWidget(b, st)
            self.gl.addLayout(hl)
            self.rows.append(btns)
        hl = QtWidgets.QHBoxLayout()
        hl.setSpacing(8)
        bottom = [(("🌐  English" if self.lang == "ar" else "🌐  عربي") + "   L1", self.toggle_lang, 3),
                  ("مسافة   Ⓨ", lambda: self.type_(" "), 12),
                  ("إخفاء   Ⓑ", self.close_, 3)]
        import shutil as _sh
        if sys.platform.startswith("linux") and _sh.which("xdg-open"):
            bottom.insert(0, ("⌨ Steam", self.steam_kb, 2))
        brow = []
        for t, fn, st in bottom:
            b = self._key(t, lambda _=False, fn=fn: fn())
            b.setProperty("special", True)
            brow.append(b)
            hl.addWidget(b, st)
        self.gl.addLayout(hl)
        self.rows.append(brow)
        self.r = min(self.r, len(self.rows) - 1)
        self.c = min(self.c, len(self.rows[self.r]) - 1)
        self.paint_cur()

    def _key(self, t, fn, w=None):
        b = QtWidgets.QPushButton(t.replace("&", "&&"))  # & وحده علامة اختصار في Qt فيختفي من الزر
        b.setObjectName("oskKey")
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        if w:
            b.setMinimumWidth(w)
        b.clicked.connect(fn)
        return b

    def paint_cur(self):
        for ri, row in enumerate(self.rows):
            for ci, b in enumerate(row):
                on = "true" if (ri, ci) == (self.r, self.c) else "false"
                if b.property("cur") != on:
                    b.setProperty("cur", on)
                    repolish(b)

    # ---------- فتح / إغلاق ----------
    def open_for(self, target):
        self.target = target
        self.setGeometry(self.parentWidget().rect())
        self.echo.setText(target.text())
        self.echo.setPlaceholderText(target.placeholderText())
        self.place()
        self.show()
        self.raise_()
        ring = getattr(getattr(self.main, "pad", None), "ring", None)
        if ring is not None:
            ring.hide()  # الإطار الذهبي للعنصر خلفها كان يظهر فوق الأزرار
        snd("open")

    def place(self):
        """كلوحة ستيم دك: بعرض الشاشة كله ملتصقة بأسفلها."""
        r = self.rect()
        w = r.width()
        self.panel.setFixedWidth(w)
        self.panel.adjustSize()
        h = self.panel.sizeHint().height()
        self.panel.setGeometry(0, r.height() - h, w, h)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.place()

    def mousePressEvent(self, ev):
        if not self.panel.geometry().contains(ev.position().toPoint()):
            self.close_()

    def close_(self):
        self.hide()
        snd("back")
        t = self.target
        self.target = None
        if t is not None:
            try:
                t.setFocus()
            except RuntimeError:
                pass
        pad = getattr(self.main, "pad", None)
        if pad is not None:
            QtCore.QTimer.singleShot(0, pad._place)  # يرجع الإطار الذهبي للعنصر المختار

    # ---------- الكتابة ----------
    def _ok(self):
        try:
            return self.target is not None and self.target.isVisible()
        except RuntimeError:
            return False

    def type_(self, ch):
        if self._ok():
            self.target.insert(ch)
            self.echo.setText(self.target.text())
            snd("key")

    def backspace(self):
        if self._ok():
            self.target.backspace()
            self.echo.setText(self.target.text())
            snd("key")

    def enter(self):
        t = self.target
        self.close_()
        if t is not None:
            try:
                t.returnPressed.emit()
            except RuntimeError:
                pass

    def toggle_shift(self):
        self.set_shift(not self.shift)

    def set_shift(self, on):
        """كلوحة ستيم دك: L2 مضغوطاً = Shift، ويرجع عند تركه. زر الشاشة يثبّته حتى الضغطة التالية."""
        if bool(on) == self.shift:
            return
        r, c = self.r, self.c
        self.shift = bool(on)
        self.build()
        self.r, self.c = min(r, len(self.rows) - 1), c
        self.c = min(self.c, len(self.rows[self.r]) - 1)
        self.paint_cur()
        self.place()

    def toggle_lang(self):
        self.lang = "en" if self.lang == "ar" else "ar"
        cfg["osk_lang"] = self.lang
        save_cfg(cfg)
        self.build()
        self.place()

    def steam_kb(self):
        """لوحة مفاتيح Steam نفسها (في وضع الألعاب على الدك)."""
        import subprocess
        try:
            subprocess.Popen(["xdg-open", "steam://open/keyboard"], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        except OSError:
            pass
        t = self.target
        self.hide()
        if t is not None:
            t.setFocus()

    # ---------- يد التحكم ----------
    def pad_dir(self, dx, dy):
        if dy:  # الزر الذي فوقه/تحته في الشاشة (الأزرار مختلفة العرض: ⌫ ↵ ⇧ والمسافة)
            x = self.rows[self.r][self.c].geometry().center().x()
            self.r = (self.r + dy) % len(self.rows)
            row = self.rows[self.r]
            self.c = min(range(len(row)), key=lambda i: abs(row[i].geometry().center().x() - x))
        else:  # اللوحة من اليسار لليمين كاللوحة الحقيقية: السهم الأيمن للزر الذي يمينه
            self.c = (self.c + dx) % len(self.rows[self.r])
        self.paint_cur()
        snd("nav")

    def pad_button(self, k, down=True):
        """كلوحة مفاتيح ستيم دك: X حذف، Y مسافة، B إغلاق، R2 إدخال، L2 Shift ما دام مضغوطاً؛
        وعندنا أيضاً ☰ إدخال وL1 تبديل اللغة."""
        if k == "lt":
            self.set_shift(down)
            return
        if not down:
            return
        if k == "a":  # click فوراً لا animateClick: ترك L2 بعدها مباشرة يعيد بناء الأزرار فيضيع الحرف
            self.rows[self.r][self.c].click()
        elif k == "x":
            self.backspace()
        elif k == "y":
            self.type_(" ")
        elif k in ("b", "back"):
            self.close_()
        elif k in ("start", "rt"):
            self.enter()
        elif k == "lb":
            self.toggle_lang()
        elif k == "rb":
            self.toggle_shift()

def snd(name):
    s_ = getattr(qt_gui, "snd", None)
    if s_ is not None:
        s_.play(name)

class PadNav(QtCore.QObject):
    """تنقل مكاني: الأسهم تنقل التحديد لأقرب عنصر في الاتجاه، A يفتح/يضغط، B رجوع، X قائمة اللعبة،
        Y بحث، Start تشغيل/إنهاء اللعبة، LB/RB تمرير الصفحة، والعصا اليمنى تمرير.
        في الشاشة الكبيرة كمكتبة ستيم دك نفسها: A يفتح صفحة اللعبة، و☰ يعرض قائمة خياراتها."""
    A, B, X, Y, LB, RB, BACK, START = "a", "b", "x", "y", "lb", "rb", "back", "start"

    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.cur = None
        self.ring = QtWidgets.QFrame(main)
        self.ring.setObjectName("padRing")
        self.ring.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.ring.hide()
        self.ring_an = QtCore.QPropertyAnimation(self.ring, b"geometry", self)
        self.ring_an.setDuration(DS_MOTION["fast"])
        self.ring_an.setEasingCurve(QtCore.QEasingCurve.Type.OutQuart)
        self.glow = QtWidgets.QGraphicsDropShadowEffect(self.ring)
        self.glow.setOffset(0, 0)
        self.ring.setGraphicsEffect(self.glow)
        self.pulse = QtCore.QVariantAnimation(self)  # نبض خفيف للإطار المضيء
        self.pulse.setDuration(1400)
        self.pulse.setStartValue(14.0)
        self.pulse.setKeyValueAt(0.5, 34.0)
        self.pulse.setEndValue(14.0)
        self.pulse.setLoopCount(-1)
        self.pulse.setEasingCurve(QtCore.QEasingCurve.Type.InOutSine)
        self.pulse.valueChanged.connect(lambda v: self.glow.setBlurRadius(float(v)))
        self.osk = None
        self.restyle()
        self.hint = PadHints()
        self.hint.hide()
        main.page_col.addWidget(self.hint)
        self.held = None
        self.rep = QtCore.QTimer(self)
        self.rep.timeout.connect(self._repeat)
        self.axes = {}
        self.scroll_t = QtCore.QTimer(self)
        self.scroll_t.setInterval(30)
        self.scroll_t.timeout.connect(self._scroll_tick)
        self.restyle()
        self.reader = PadReader()
        self.reader.button.connect(self.on_button)
        self.reader.axis.connect(self.on_axis)
        app_events.add(self, QtCore.QEvent.Type.Resize, QtCore.QEvent.Type.MouseMove, QtCore.QEvent.Type.MouseButtonPress)

    def restyle(self):
        """شكل مؤشر التحديد وتلميح الأزرار حسب الوضع (عادي / شاشة كبيرة)."""
        acc = colors.get("accent", "#E0BC72")
        wide = 4 if BIGMODE["on"] else 3
        self.ring.setStyleSheet("#padRing{border:%dpx solid %s;border-radius:%dpx;background:transparent;}"
                                % (wide, acc, 18 if BIGMODE["on"] else 14))
        self.glow.setColor(QtGui.QColor(acc))
        self.glow.setBlurRadius(24)
        if BIGMODE["on"]:
            if self.pulse.state() != QtCore.QAbstractAnimation.State.Running:
                self.pulse.start()
        else:
            self.pulse.stop()
        if hasattr(self, "hint"):
            self.hints()
            self.hint.setVisible(BIGMODE["on"] or self.ring.isVisible())

    def on_shelf(self):
        return BIGMODE["on"] and self.main.pages.currentIndex() == 0 and self.main.shelf.isVisible()

    def hints(self):
        """ما تفعله الأزرار في الشاشة الحالية."""
        if not BIGMODE["on"]:
            it = (("A", "فتح"), ("B", "رجوع"), ("X", "القائمة"), ("Y", "بحث"), ("☰", "تشغيل"), ("LB RB", "تمرير"))
        elif self.on_shelf():
            it = [("A", "صفحة اللعبة"), ("☰", "الخيارات"), ("X", "الفلاتر"), ("Y", "الترتيب والعرض"),
                  ("L1 R1", "الأقسام"), ("⧉", "بحث")]
        elif self.main.pages.currentIndex() == 4:
            it = (("A", "اختيار"), ("B", "رجوع"), ("☰", "الخيارات"), ("⧉", "بحث"), ("L1 R1", "الأقسام"))
        elif self.main.pages.currentIndex() == 0:
            it = (("A", "اختيار"), ("B", "رجوع"), ("☰", "الخيارات"), ("X", "الفلاتر"), ("Y", "الترتيب والعرض"),
                  ("⧉", "بحث"), ("L1 R1", "الأقسام"))
        else:
            it = (("A", "اختيار"), ("B", "رجوع"), ("X", "القائمة"), ("⧉", "بحث"), ("L1 R1", "الأقسام"))
        self.hint.set_items(list(it))

    def shelf_button(self, num):
        """أزرار صف الأغلفة كمكتبة ستيم دك: A صفحة اللعبة، ☰ قائمة خياراتها، X الفلاتر، Y الترتيب، و⧉ (View) البحث."""
        m = self.main
        card = m.shelf.card()
        if num == self.BACK:
            m.open_spot()
            sp = getattr(m, "spot", None)
            if sp is not None and sp.isVisible():
                QtCore.QTimer.singleShot(120, lambda: self.keyboard(sp.ed))
            return True
        if card is None or num not in (self.A, self.X, self.Y, self.START) or not isinstance(self.cur, BigCover):
            return False
        if num == self.A or isinstance(card, GameCard) and not os.path.exists(card.path):
            snd("open")
            card.open()
            QtCore.QTimer.singleShot(250, lambda: self._set(self._first_on_page()))
        elif num == self.START:
            snd("open")
            self.menu()
            return True
        else:  # كمكتبة ستيم دك: X الفلاتر، Y الترتيب (لغة اللعبة وترجمة الشاشة في أعلى قائمة ☰)
            snd("open")
            self.lib_menu(num == self.X, self.cur.mapToGlobal(self.cur.rect().center()))
            return True
        m.refresh_library()
        QtCore.QTimer.singleShot(200, self.hints)
        return True

    # ---------- إظهار وإخفاء مؤشر التحديد ----------
    def eventFilter(self, obj, ev):
        if ev.type() == QtCore.QEvent.Type.Resize and obj is self.main and self.ring.isVisible():
            QtCore.QTimer.singleShot(0, self._place)  # ملء الشاشة يصل بعد التحديد: الإطار يلحق بعنصره
        if ev.type() == QtCore.QEvent.Type.MouseMove and self.ring.isVisible() and not BIGMODE["on"]:
            self.ring.hide()
            self.hint.hide()
        elif ev.type() == QtCore.QEvent.Type.MouseButtonPress and BIGMODE["on"] \
                and isinstance(obj, QtWidgets.QLineEdit) and not obj.isReadOnly() and obj.window() is self.main:
            QtCore.QTimer.singleShot(0, lambda o=obj: self.keyboard(o))  # لمس حقل نص: لوحة المفاتيح
        return False

    def keyboard(self, target):
        if self.osk is None:
            self.osk = Osk(self.main)
        try:
            if target.isVisible() and not self.osk.isVisible():
                self.osk.open_for(target)
        except RuntimeError:
            pass

    def _osk_on(self):
        return self.osk is not None and self.osk.isVisible()

    def _alive(self, w):
        try:
            return w is not None and w.isVisible() and w.window() is self.main
        except RuntimeError:
            return False

    def _place(self, scrolling=False):
        w = self.cur
        if not self._alive(w) or self._osk_on():  # لوحة المفاتيح مفتوحة: مؤشرها هو الزر المضاء، لا الإطار الذهبي
            self.ring.hide()
            return
        if isinstance(w, (BigCover, StoreGrid)):  # الغلاف المختار له إطاره
            self.ring.hide()
            self.hint.show()
            return
        tl = w.mapTo(self.main, QtCore.QPoint(0, 0))
        pad_ = 7 if BIGMODE["on"] else 5
        g = QtCore.QRect(tl.x() - pad_, tl.y() - pad_, w.width() + 2 * pad_, w.height() + 2 * pad_)
        if scrolling and self.ring_an.state() == QtCore.QAbstractAnimation.State.Running:
            self.ring_an.setEndValue(g)  # الصفحة تتحرك تحته: يكمل حركته نحو المكان الجديد ولا يبدأها من جديد
        elif scrolling:
            self.ring.setGeometry(g)
        elif self.ring.isVisible() and self.ring.geometry() != g:  # المؤشر ينزلق بنعومة للعنصر الجديد
            self.ring_an.stop()
            self.ring_an.setStartValue(self.ring.geometry())
            self.ring_an.setEndValue(g)
            self.ring_an.start()
        else:
            self.ring.setGeometry(g)
        self.ring.show()
        self.ring.raise_()
        self.hint.show()

    def _set(self, w):
        old = self.cur
        if old is not w and isinstance(old, StoreGrid) and self._alive(old):
            old.setCurrentRow(-1)
        self.cur = w
        if isinstance(w, StoreGrid) and w.count():  # الدخول إلى الشبكة: أقرب غلاف لمكان التحديد السابق
            near = old is not w and self._alive(old)
            if w.currentRow() < 0 or near:
                w.setCurrentRow(w.nearest(self._rect(old).center(), self.main) if near else 0)
            self.ring.hide()
            w.scrollTo(w.currentIndex())
            self.hint.show()
            return
        if w is None:
            self.ring.hide()
            return
        p = w.parentWidget()
        while p is not None:
            if isinstance(p, QtWidgets.QScrollArea):
                self._follow(p, w)
                break
            p = p.parentWidget()
        if isinstance(w, BigCover):
            w.shelf.select(w.i)
        if isinstance(w, (QtWidgets.QLineEdit, QtWidgets.QAbstractSpinBox)):
            w.setFocus()
        else:  # حقل تركناه: لا يبقى بإطاره المضيء كأنه المختار
            fw = QtWidgets.QApplication.focusWidget()
            if isinstance(fw, (QtWidgets.QLineEdit, QtWidgets.QAbstractSpinBox)) and fw.window() is self.main:
                fw.clearFocus()
        QtCore.QTimer.singleShot(0, self._place)

    def _follow(self, area, w, part=None):
        """التمرير يتبع التحديد بحركة ناعمة (والمؤشر يتحرك معه)."""
        sb = area.verticalScrollBar()
        part = part or w.rect()  # part: عنصر داخل شبكة طويلة
        top = w.mapTo(area.widget(), part.topLeft()).y()
        vh = area.viewport().height()
        # الهامش لا يزيد عن المساحة الباقية حول العنصر: غلاف طويل على شاشة الدك + هامشين أطول من العرض،
        # فكان «خارج الشاشة» من فوق ثم من تحت بالتناوب، والصفحة تهتز مع كل نقلة في الصف نفسه
        m = max(0, min(90 if BIGMODE["on"] else 60, (vh - part.height()) // 2))
        tgt = sb.value()
        if top - m < sb.value():
            tgt = top - m
        elif top + part.height() + m > sb.value() + vh:
            tgt = top + part.height() + m - vh
        tgt = max(sb.minimum(), min(sb.maximum(), tgt))
        self._scroll_to(area, tgt)

    def _scroll_to(self, area, tgt):
        sb = area.verticalScrollBar()
        old = getattr(self, "scroll_an", None)
        if old is not None:  # نقلة قبل انتهاء السابقة: حركتان على الشريط نفسه تتجاذبان الصفحة
            try:
                old.stop()
            except RuntimeError:
                pass
            self.scroll_an = None
        if tgt == sb.value():
            return
        an = self.scroll_an = QtCore.QPropertyAnimation(sb, b"value", sb)
        an.setDuration(DS_MOTION["base"])
        an.setEasingCurve(QtCore.QEasingCurve.Type.OutQuart)
        an.setStartValue(sb.value())
        an.setEndValue(tgt)
        an.valueChanged.connect(lambda *_: self._place(True))
        an.start()

    # ---------- العناصر القابلة للتحديد ----------
    def _in_toast(self, w):
        p = w
        while p is not None and p is not self.main:
            if p.objectName() == "toast":
                return True
            p = p.parentWidget()
        return False

    def _cands(self):
        out = []
        cur_toast = self._alive(self.cur) and self._in_toast(self.cur)
        kinds = (BigCover, QtWidgets.QAbstractButton, QtWidgets.QComboBox, QtWidgets.QLineEdit,
                 QtWidgets.QAbstractSpinBox, QtWidgets.QListWidget)
        for w in self.main.findChildren(QtWidgets.QWidget):
            if not isinstance(w, kinds) or w is self.ring or w.objectName() == "chipBrand":
                continue
            try:
                if not w.isVisibleTo(self.main) or not w.isEnabled() or w.width() < 8 or w.height() < 8:
                    continue
            except RuntimeError:
                continue
            par = w.parentWidget()
            while par is not None and par is not self.main and par.isVisible():
                par = par.parentWidget()
            if par is not None and par is not self.main:
                continue
            if not cur_toast and self._in_toast(w):
                continue  # الإشعارات المنبثقة تختفي وحدها: لا تخطف التحديد من الصفحة تحتها
            if isinstance(w.parentWidget(), (QtWidgets.QAbstractSpinBox, QtWidgets.QComboBox, QtWidgets.QKeySequenceEdit)):
                continue  # جزء داخلي من عنصر (حقل خانة الأرقام أو القائمة)، والاختصار يُكتب بلوحة المفاتيح
            out.append(w)
        return out

    def _zone(self, w):
        """المنطقة التي فيها العنصر: أقرب إشعار منبثق أو منطقة تمرير أو ابن مباشر للنافذة."""
        top = self.main.centralWidget()
        z, p = None, w
        while p is not None and p is not self.main:
            if p.objectName() in ("toast",) or isinstance(p, QtWidgets.QScrollArea):
                return p
            if p.parentWidget() is top:
                z = p
            p = p.parentWidget()
        return z

    def _rect(self, w, at=None):
        """مكان العنصر على الشاشة. ومن الشبكة: لعبتها المختارة، وإلا الأقرب إلى at."""
        if isinstance(w, StoreGrid) and w.count():
            i = w.currentRow() if w.currentRow() >= 0 else w.nearest(at, self.main) if at is not None else 0
            r = w.visualRect(w.model().index(i, 0))
            return QtCore.QRect(w.viewport().mapTo(self.main, r.topLeft()), r.size())
        tl = w.mapTo(self.main, QtCore.QPoint(0, 0))
        return QtCore.QRect(tl, w.size())

    def _first(self):
        c = self._cands()
        if not c:
            return None
        if self.on_shelf() and self.main.shelf.covers:
            return self.main.shelf.covers[self.main.shelf.cur]
        if self.main.pages.currentIndex() == 3 and self.main.set_pill.target() is not None:
            return self.main.set_pill.target()  # الإعدادات: القسم المفتوح
        if self.main.pages.currentIndex() == 7 and self.main.shop_front_on() and self.main.shop_hero is not None:
            return self.main.shop_hero.buy
        if self.main.pages.currentIndex() == PAGE_FREE and self.main.free_hero is not None:
            return self.main.free_hero.buy
        if self.main.pages.currentIndex() == 7 and self.main.shop_list.isVisible() and self.main.shop_list.count():
            return self.main.shop_list
        if self.main.pages.currentIndex() == 8 and self._alive(self.main.shop_go):
            return self.main.shop_go
        if self.main.pages.currentIndex() == 0:  # اللعبة التي كان عليها التحديد (رجوع من صفحتها)، وإلا أول المكتبة
            gs = [g for g in [self.main.lib_recent.grid] + self.main.grids if g.count() and self._alive(g)]
            if gs:
                return next((g for g in gs if g.currentRow() >= 0), gs[0])
        # المحتوى العربي يبدأ من اليمين: أعلى عنصر ثم أقصى اليمين
        return min(c, key=lambda w: (self._rect(w).top() // 20, -self._rect(w).right()))

    def _list_step(self, lw, dx, dy):
        """داخل شبكة قائمة (ألعاب غير مثبتة، أو متجر): الاتجاه ينقل لأقرب لعبة في نفس الاتجاه على الشاشة
        (يعمل مع العربية من اليمين لليسار)، وعند الحافة يخرج التحديد من الشبكة."""
        if lw.count() == 0:
            return False
        if lw.currentItem() is None:
            lw.setCurrentRow(0)
            return True
        try:
            lw.doItemsLayout()
        except Exception:  # noqa
            pass
        c = lw.visualItemRect(lw.currentItem()).center()
        best, bs = None, None
        for i in range(lw.count()):
            it = lw.item(i)
            if it is lw.currentItem() or it.isHidden():
                continue
            r = lw.visualItemRect(it).center()
            ddx, ddy = r.x() - c.x(), r.y() - c.y()
            main_d = ddx * dx + ddy * dy
            if main_d <= 4:
                continue
            score = main_d + (abs(ddy) if dx else abs(ddx)) * 2.2
            if bs is None or score < bs:
                best, bs = it, score
        if best is None:
            return False
        lw.setCurrentItem(best)
        lw.scrollToItem(best)
        return True

    # ---------- الإعدادات: قائمة الأقسام يميناً وخياراتها يساراً ----------
    def _in(self, w, parent):
        return parent is not None and (w is parent or parent.isAncestorOf(w))

    def _settings_enter(self):
        """من القائمة إلى الخيارات: أول خيار ظاهر في القسم المفتوح."""
        area = self.main.set_stack.currentWidget()
        view = QtCore.QRect(area.viewport().mapTo(self.main, QtCore.QPoint(0, 0)), area.viewport().size())
        c = [w for w in self._cands() if self._in(w, area)]
        seen = [w for w in c if view.contains(self._rect(w).center())] or c
        if seen:
            self._set(min(seen, key=lambda w: (self._rect(w).center().y() // 12, -self._rect(w).right())))
        return bool(seen)

    def _settings_step(self, dx, dy):
        """يعيد True إن عالج الضغطة. فوق/تحت في القائمة يفتح القسم مباشرة، يسار يدخل خياراته، ويمين يرجع للقائمة."""
        m, cur = self.main, self.cur
        if m.pages.currentIndex() != 3:
            return False
        btns = [b for b in m.set_pill.buttons if not b.isHidden()]
        sec, find = m.set_pill.target(), m.set_find
        find = find if find.isVisible() else None
        area = m.set_stack.currentWidget()
        if self._in(cur, m.set_pill.parentWidget()):
            if dx:
                if dx < 0:
                    self._settings_enter()
                return True
            i = btns.index(cur) + dy if cur in btns else (btns.index(sec) if dy > 0 and sec in btns else -1)
            if 0 <= i < len(btns):
                self._set(btns[i])
                btns[i].setChecked(True)
                return True
            if dy > 0:
                return True
            if cur is not find and find is not None:
                self._set(find)
                return True
            tab = next((b for b, k in getattr(m, "big_tabs", []) if k == 3 and b.isVisible()), None)
            if tab is not None:
                self._set(tab)  # من أعلى القائمة إلى الشريط العلوي
            return tab is not None
        if not self._in(cur, area):
            if dy > 0 and sec is not None:  # من الشريط العلوي: إلى القسم المفتوح
                self._set(sec)
                return True
            return False
        r0 = self._rect(cur)
        c = [(w, self._rect(w)) for w in self._cands() if w is not cur and self._in(w, area)]
        if dx:
            row = [(abs(r.center().x() - r0.center().x()), i, w) for i, (w, r) in enumerate(c)
                   if (r.center().x() - r0.center().x()) * dx > 4 and r.top() < r0.bottom() and r.bottom() > r0.top()]
            if row:
                self._set(min(row)[2])
            elif dx > 0 and sec is not None:
                self._set(sec)
            return True
        nxt = [((r.center().y() - r0.center().y()) * dy + abs(r.center().x() - r0.center().x()) * 0.05, i, w)
               for i, (w, r) in enumerate(c) if (r.center().y() - r0.center().y()) * dy > 6]
        if nxt:
            self._set(min(nxt)[2])
        else:  # آخر خيار: نُظهر بقية الصفحة (نص بلا أزرار)
            self._scroll_to(area, area.verticalScrollBar().maximum() if dy > 0 else 0)
        return True

    def move(self, dx, dy):
        if not self._alive(self.cur):
            self._set(self._first())
            return
        if self._settings_step(dx, dy):
            snd("nav")
            return
        if dx and isinstance(self.cur, BigCover):
            sh = self.cur.shelf
            i = sh.cur - dx  # التالي إلى اليسار
            if 0 <= i < len(sh.covers):
                sh.covers[i].show()
                self._set(sh.covers[i])
                snd("nav")
            return
        if isinstance(self.cur, QtWidgets.QListWidget) and self._list_step(self.cur, dx, dy):
            snd("nav")
            return
        cr = self._rect(self.cur)
        c = cr.center()
        here = self._zone(self.cur)
        best, bs = None, None
        for w in self._cands():
            if w is self.cur:
                continue
            wr = self._rect(w, c)
            r = wr.center()
            ddx, ddy = r.x() - c.x(), r.y() - c.y()
            main_d = ddx * dx + ddy * dy
            if main_d <= 4:
                continue
            side = abs(ddy) if dx else abs(ddx)
            if dx and side > main_d and side > (wr.height() + cr.height()) // 2:
                continue  # يمين/يسار يبقى في الصف: كان يقفز إلى الشريط العلوي لأنه «أبعد يساراً» بقليل
            score = main_d + side * 2.2
            # الأولوية للمكان الذي فيه المؤشر (الشريط الجانبي، بطاقة التنزيل، محتوى الصفحة): ستيم دك — كان التحديد
            # يقفز لعنصر متداخل من منطقة أخرى (إشعار أو بطاقة فوق الصفحة). ننتقل لمنطقة أخرى فقط إن لم يبقَ في الاتجاه شيء
            z = self._zone(w)
            if z is not here:
                if isinstance(z, QtWidgets.QScrollArea) and not isinstance(w, StoreGrid) and not z.viewport().rect().contains(
                        w.mapTo(z.viewport(), w.rect().center())):
                    continue  # في صفحة أخرى وخارج الظاهر منها بعد التمرير: مكانه المحسوب ليس على الشاشة
                score += 100000
            if bs is None or score < bs:
                best, bs = w, score
        if best is not None:
            self._set(best)
            snd("nav")

    # ---------- الأزرار ----------
    def _key(self, target, key, mods=Qt.KeyboardModifier.NoModifier):
        if target is None:
            return
        for t in (QtCore.QEvent.Type.KeyPress, QtCore.QEvent.Type.KeyRelease):
            QtWidgets.QApplication.sendEvent(target, QtGui.QKeyEvent(t, key, mods))

    def _overlay(self):
        """قائمة أو نافذة حوار مفتوحة فوق البرنامج: نرسل لها مفاتيح عادية."""
        app_ = QtWidgets.QApplication.instance()
        return app_.activePopupWidget() or app_.activeModalWidget() or \
            (self.main.spot if getattr(self.main, "spot", None) is not None and self.main.spot.isVisible() else None)

    def direction(self, dx, dy):
        if self._osk_on():
            self.osk.pad_dir(dx, dy)
            return
        ov = self._overlay()
        if ov is not None:
            self.ring.hide()
            tgt = QtWidgets.QApplication.focusWidget() or ov
            if isinstance(ov, QtWidgets.QMenu) or isinstance(tgt, (QtWidgets.QAbstractItemView, QtWidgets.QLineEdit)):
                key = {(0, -1): Qt.Key.Key_Up, (0, 1): Qt.Key.Key_Down,
                       (-1, 0): Qt.Key.Key_Left, (1, 0): Qt.Key.Key_Right}[(dx, dy)]
                self._key(ov if isinstance(ov, QtWidgets.QMenu) else tgt, key)
            else:  # نافذة حوار: التنقل بين أزرارها
                back = dx < 0 or dy < 0
                self._key(tgt, Qt.Key.Key_Backtab if back else Qt.Key.Key_Tab,
                          Qt.KeyboardModifier.ShiftModifier if back else Qt.KeyboardModifier.NoModifier)
            return
        self.move(dx, dy)

    def activate(self):
        ov = self._overlay()
        if ov is not None:
            fw = QtWidgets.QApplication.focusWidget()
            if isinstance(fw, QtWidgets.QAbstractButton) and fw.window() is ov.window():
                fw.animateClick()
            else:
                self._key(ov if isinstance(ov, QtWidgets.QMenu) else (fw or ov), Qt.Key.Key_Return)
            return
        w = self.cur
        if not self._alive(w):
            self._set(self._first())
            return
        snd("open")
        if isinstance(w, QtWidgets.QLineEdit) and BIGMODE["on"] and not w.isReadOnly():
            self.keyboard(w)
            return
        card = self._card()
        if card is not None:
            card.open()
            QtCore.QTimer.singleShot(250, lambda: self._set(self._first_on_page()))
        elif isinstance(w, QtWidgets.QComboBox):
            w.showPopup()
        elif isinstance(w, QtWidgets.QAbstractSpinBox) and BIGMODE["on"] and w.findChild(QtWidgets.QLineEdit):
            self.keyboard(w.findChild(QtWidgets.QLineEdit))
        elif isinstance(w, QtWidgets.QListWidget):
            if w.currentItem() is None and w.count():
                w.setCurrentRow(0)
            elif w.currentItem() is not None:
                w.itemActivated.emit(w.currentItem())
        elif isinstance(w, QtWidgets.QAbstractButton):
            w.animateClick()
            QtCore.QTimer.singleShot(300, self._recheck)
        else:
            w.setFocus()

    def _card(self):
        """اللعبة المختارة في المكتبة، أو None."""
        if isinstance(self.cur, BigCover) and self._alive(self.cur):
            return self.cur.card
        return self.cur.card(self.cur.currentIndex()) if isinstance(self.cur, LibGrid) and self._alive(self.cur) else None

    def _first_on_page(self):
        """بعد فتح صفحة لعبة: التحديد على زر التشغيل."""
        pb = getattr(self.main, "big_play", None) if BIGMODE["on"] else None
        if self._alive(pb):
            return pb
        pb = getattr(self.main, "game_play", None)
        if self._alive(pb):
            return pb
        return self._first()

    def _recheck(self):
        if not self._alive(self.cur):
            self._set(self._first())
        else:
            self._place()

    def back(self):
        ov = self._overlay()
        if ov is not None:
            self._key(ov if not isinstance(ov, QtWidgets.QWidget) else (QtWidgets.QApplication.focusWidget() or ov),
                      Qt.Key.Key_Escape)
            if isinstance(ov, QtWidgets.QMenu):
                ov.close()
            return
        fw = QtWidgets.QApplication.focusWidget()
        if isinstance(fw, QtWidgets.QLineEdit) and fw.hasFocus() and fw.text():
            fw.clearFocus()
            return
        i = self.main.pages.currentIndex()
        if i == 3 and self.main.storage_back():
            snd("back")
            return
        if i == 3 and self._alive(self.cur) and self._in(self.cur, self.main.set_stack) and self.main.set_pill.target():
            snd("back")  # من خيار إلى قائمة الأقسام، ثم B ثانية تخرج من الإعدادات
            self._set(self.main.set_pill.target())
            return
        if i in (3, 4, 7, 8) or (BIGMODE["on"] and (i != 0 or self.main.big_grid)):
            snd("back")
            if BIGMODE["on"]:
                self.main.big_go_back()
            else:
                self.main.go_back()
            QtCore.QTimer.singleShot(250, lambda: self._set(self._first()))

    def menu(self):
        p, card = None, self._card()
        if card is not None:
            r = self._rect(self.cur)
            self._popup(card.menu(), self.main.mapToGlobal(r.center()))
            return
        if isinstance(self.cur, StoreGrid) and self.cur.currentItem() is not None:
            self.cur.menu(self.cur.visualRect(self.cur.currentIndex()).center())
            return
        if self.main.pages.currentIndex() == 4 and getattr(self.main, "game_path", None):
            p = self.main.game_path
            it = lib_get(p) or {"path": p}
            at = self.main.mapToGlobal(self.main.rect().center())
        if p:
            self.game_menu(p, it, at)

    def game_menu(self, p, it, at):
        """قائمة خيارات اللعبة (☰ في ستيم دك): تشغيل، ترجمة الشاشة، اللغة، المجلد، الإزالة…"""
        self._popup(self.main.build_game_menu(p, it), at)

    def lib_menu(self, filters, at):
        """X الفلاتر وY الترتيب، كمكتبة ستيم دك."""
        self._popup(self.main.build_lib_filter_menu() if filters else self.main.build_lib_menu(), at)

    def _popup(self, m, at):
        """يفتح قائمة وأول خيار فيها محدد."""
        m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        m.popup(at)
        QtCore.QTimer.singleShot(50, lambda: self._key(m, Qt.Key.Key_Down))

    def start(self):
        if self.main.pages.currentIndex() == 4 and getattr(self.main, "game_path", None):
            self.main.play_or_end(self.main.game_path)
        elif self._card() is not None and self._card().can_play():
            self._card().play()

    def _active(self):
        # أثناء اللعب لا نتدخل: الأزرار للعبة، والبرنامج يستجيب فقط إذا كانت نافذته هي النشطة
        return QtWidgets.QApplication.applicationState() == Qt.ApplicationState.ApplicationActive

    def on_button(self, num, down):
        if self._active() and self._osk_on() and num == "lt":  # Shift ما دام L2 مضغوطاً: نحتاج الترك أيضاً
            self.osk.pad_button(num, down)
            return
        if not down or not self._active():
            return
        if self._osk_on():
            self.osk.pad_button(num)
            return
        if self.on_shelf() and self._overlay() is None and self.shelf_button(num):
            return
        if BIGMODE["on"] and num in (self.X, self.Y) and self._overlay() is None and self.main.pages.currentIndex() in (0, 4):
            # كستيم دك: في المكتبة X الفلاتر وY الترتيب، وفي صفحة اللعبة لا يفعلان شيئاً
            if self.main.pages.currentIndex() == 0:
                snd("open")
                at = self.cur.mapToGlobal(self.cur.rect().center()) if self._alive(self.cur) else \
                    self.main.mapToGlobal(self.main.rect().center())
                self.lib_menu(num == self.X, at)
            return
        if BIGMODE["on"] and num == self.BACK and self._overlay() is None:  # ⧉ البحث في كل مكان
            self.main.open_spot()
            sp = getattr(self.main, "spot", None)
            if sp is not None and sp.isVisible():
                QtCore.QTimer.singleShot(120, lambda: self.keyboard(sp.ed))
            return
        if BIGMODE["on"] and num in (self.LB, self.RB, self.START) and self._overlay() is None:
            if num == self.START:  # ☰ قائمة خيارات اللعبة (الغلاف المختار أو صفحة اللعبة)، ولا يفتح الإعدادات أبداً
                if isinstance(self.cur, (BigCover, StoreGrid)) and self._alive(self.cur) or \
                        (self.main.pages.currentIndex() == 4 and getattr(self.main, "game_path", None)):
                    snd("open")
                    self.menu()
                return
            else:
                snd("nav")
                # الأقسام مرتبة من اليمين لليسار: R1 يذهب يميناً (السابق) و L1 يساراً (التالي)
                self.main.big_section(1 if num == self.LB else -1)
            QtCore.QTimer.singleShot(260, lambda: self._set(self._first()))
            return
        if num == self.A:
            self.activate()
        elif num == self.B:
            self.back()
        elif num == self.X:
            self.menu()
        elif num == self.Y:
            self.main.open_spot()
        elif num == self.START:
            self.start()
        elif num in (self.LB, self.RB):
            self._page_scroll(-1 if num == self.LB else 1)
        if self.ring.isVisible() or self.cur is not None:
            QtCore.QTimer.singleShot(60, self._recheck)

    # ---------- العصا والأسهم مع التكرار عند الإمساك ----------
    def on_axis(self, num, v):
        self.axes[num] = v
        if num in ("rx", "ry"):  # العصا اليمنى: تمرير
            if abs(v) > 0.25 and not self.scroll_t.isActive():
                self.scroll_t.start()
            return
        if num not in ("lx", "ly", "dx", "dy"):
            return
        sx = self.axes.get("dx", 0) or self.axes.get("lx", 0)
        sy = self.axes.get("dy", 0) or self.axes.get("ly", 0)
        dx = 1 if sx > 0.6 else -1 if sx < -0.6 else 0
        dy = 1 if sy > 0.6 else -1 if sy < -0.6 else 0
        d = (dx, 0) if dx and abs(sx) >= abs(sy) else (0, dy) if dy else (dx, 0) if dx else None
        if d == self.held:
            return
        self.held = d
        self.rep.stop()
        if d and self._active():
            self.direction(*d)
            self.rep.start(380)

    def _repeat(self):
        if self.held and self._active():
            self.direction(*self.held)
            self.rep.start(130)

    def _scroll_area(self):
        w = self.cur if self._alive(self.cur) else None
        p = w.parentWidget() if w else None
        while p is not None:
            if isinstance(p, QtWidgets.QScrollArea):
                return p
            p = p.parentWidget()
        areas = [a for a in self.main.findChildren(QtWidgets.QScrollArea) if a.isVisible()]
        return max(areas, key=lambda a: a.width() * a.height()) if areas else None

    def _scroll_tick(self):
        v = self.axes.get("ry", 0)
        if abs(v) < 0.25:
            self.scroll_t.stop()
            return
        a = self._scroll_area()
        if a is not None:
            sb = a.verticalScrollBar()
            sb.setValue(sb.value() + int(v * 28))
            self._place()

    def _page_scroll(self, d):
        a = self._scroll_area()
        if a is not None:
            sb = a.verticalScrollBar()
            sb.setValue(sb.value() + d * int(a.viewport().height() * 0.85))
            QtCore.QTimer.singleShot(30, self._place)

