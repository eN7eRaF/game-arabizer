"""ترجمة الشاشة ونافذة لعبة حقيقية (عملية وحدها) على ويندوز ولينكس X11: الطبقة تطابق النافذة مع تكبير النظام وشاشة ثانية
وتغيير الحجم، وتصغير النافذة لا ينهي الترجمة، وإغلاقها ينهيها. القراءة وحدها مصنوعة.
لينكس: يحتاج شاشة X11 ومدير نوافذ، والفحص يشغّل Xvfb وopenbox بنفسه (وشاشتين وهميتين، الثانية مكبّرة)."""
import ctypes as C
import os
import subprocess
import sys
import threading
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as H  # noqa: E402

WIN, LINUX = os.name == "nt", sys.platform.startswith("linux")


def game():
    """نافذة «اللعبة»: تستقبل الأوامر سطراً سطراً من stdin. مقاساتها بكسلات الجهاز (بلا تكبير)."""
    from PySide6 import QtCore, QtGui, QtWidgets
    app = QtWidgets.QApplication([])

    class Bus(QtCore.QObject):
        cmd = QtCore.Signal(str)

    class Game(QtWidgets.QWidget):
        def paintEvent(self, ev):
            p = QtGui.QPainter(self)
            p.fillRect(self.rect(), QtGui.QColor(20, 60, 90))
            p.end()
    w = Game()
    w.setWindowTitle("Fake Game")
    w.setGeometry(100, 80, 800, 450)
    w.show()

    def on(c):
        a = c.split()
        if a[0] == "min":
            w.showMinimized()
        elif a[0] == "back":
            w.showNormal()
            w.raise_()
            w.activateWindow()
        elif a[0] == "new":  # ألعاب تعيد إنشاء نافذتها حين يتغير وضع العرض
            w.hide()
            w.destroy()
            w.setWindowFlags(QtCore.Qt.WindowType.FramelessWindowHint)
            w.setGeometry(60, 40, 1100, 620)
            w.show()
        elif a[0] == "go":
            w.setGeometry(*[int(v) for v in a[1:]])
        else:
            app.quit()
    bus = Bus()
    bus.cmd.connect(on)

    def rd():
        for ln in sys.stdin:
            bus.cmd.emit(ln.strip())
        bus.cmd.emit("quit")
    threading.Thread(target=rd, daemon=True).start()
    app.exec()
    os._exit(0)


def main():
    H.fresh_home("arabizer-screen-window-")
    APP = H.load_app()
    H.patch_offline_translation(APP)
    from PySide6 import QtCore, QtGui, QtWidgets
    fails = []
    for k in ("information", "warning", "critical", "question"):
        setattr(QtWidgets.QMessageBox, k, staticmethod(lambda *a, **kw: print("نافذة:", a[1:3])))
    QtWidgets.QDialog.exec = lambda self: (print("نافذة:", self.windowTitle()), 0)[1]
    APP.screen_backend = lambda: ("test", "")
    APP.GameLang.read = lambda self, png, be, cut=None: [
        {"text": "The elder has been waiting for you.", "x": 60, "y": 300, "w": 500, "h": 30, "lh": 30, "n": 1}]

    def spot(wid):
        """مكان نافذة على الشاشة كما يراه النظام نفسه."""
        if WIN:
            from ctypes import wintypes as W
            rc = W.RECT()
            C.windll.user32.GetWindowRect(W.HWND(wid), C.byref(rc))
            return rc.left, rc.top, rc.right - rc.left, rc.bottom - rc.top
        return APP._X11.get().geometry(wid)

    def until(f, sec):
        t = time.time() + sec
        while time.time() < t and not f():
            yield 100

    def steps(w):
        for sc in QtGui.QGuiApplication.screens():
            print("شاشة", sc.name(), sc.geometry().getRect(), sc.devicePixelRatio(), flush=True)
        env = dict(os.environ, QT_SCALE_FACTOR="1", QT_ENABLE_HIGHDPI_SCALING="0", QT_SCREEN_SCALE_FACTORS="")
        g = subprocess.Popen([sys.executable, os.path.abspath(__file__), "game"], stdin=subprocess.PIPE, text=True, env=env)

        def tell(c):
            g.stdin.write(c + "\n")
            g.stdin.flush()

        def check(name):
            yield from until(lambda: near(), 6)
            a, b = spot(int(s.overlay.winId())), now()
            print("%s: الطبقة %s اللعبة %s" % (name, a, b), flush=True)
            if not near():
                fails.append("%s: الطبقة %s واللعبة %s" % (name, a, b))

        def now():
            x = APP.window_by_id(s.win["id"])
            return tuple(x[k] for k in "xywh") if x else None

        def near():
            a, b = spot(int(s.overlay.winId())), now()
            return bool(b) and all(abs(i - j) <= 2 for i, j in zip(a, b))
        try:
            win = []
            yield from until(lambda: win.extend(x for x in APP.list_windows() if x["pid"] == g.pid) or win, 25)
            assert win, "نافذة اللعبة لم تظهر"
            s = w.screen_start(win=win[0])
            yield from until(lambda: s.overlay.items, 20)
            assert s.overlay.items, "بلا ترجمة: %s" % s.last_err
            yield from check("البداية")
            tell("go 160 140 1000 560")
            yield 1200
            yield from check("نُقلت وكبرت")
            yield from until(lambda: s.overlay.items, 10)
            if len(QtGui.QGuiApplication.screens()) > 1:
                tell("go 1440 120 900 500")
                yield 1200
                yield from check("الشاشة الثانية")
                yield from until(lambda: s.overlay.items, 10)
                if not s.overlay.items:
                    fails.append("لا ترجمة على الشاشة الثانية: %s" % s.last_err)
            tell("min")
            yield 5000
            print("مصغّرة: تعمل %s، مخفية %s، %s" % (s.alive, s.overlay.away, APP.game_view(s.win)[0]), flush=True)
            if not s.alive:
                fails.append("تصغير اللعبة أنهى ترجمة الشاشة")
                return
            if not s.overlay.away:
                fails.append("اللعبة مصغّرة والترجمة ما زالت على الشاشة")
            n = s.n_ocr
            yield 1500
            if s.n_ocr != n:
                fails.append("القراءة مستمرة واللعبة مصغّرة")
            tell("back")
            yield from until(lambda: not s.overlay.away and s.overlay.items, 12)
            if s.overlay.away or not s.overlay.items:
                fails.append("الترجمة لم تعد بعد الرجوع من التصغير")
            yield from check("بعد التصغير")
            old = s.win["id"]
            tell("new")
            yield from until(lambda: s.win["id"] != old, 6)
            if not s.alive or s.win["id"] == old:
                fails.append("اللعبة أعادت إنشاء نافذتها فضاعت الترجمة")
                return
            yield from check("نافذة جديدة")
            tell("quit")
            yield from until(lambda: not s.alive, 10)
            if s.alive:
                fails.append("أُغلقت اللعبة وترجمة الشاشة ما زالت تعمل")
        finally:
            g.kill()

    def flow():
        yield from until(lambda: getattr(APP.qt_gui, "main", None) and APP.qt_gui.main.isVisible(), 40)
        w = APP.qt_gui.main
        w.showMinimized()
        yield 500
        yield from steps(w)
    gen = flow()

    def tick():
        try:
            ms = next(gen)
        except StopIteration:
            QtWidgets.QApplication.instance().quit()
            return
        except Exception:  # noqa
            fails.append(traceback.format_exc())
            QtWidgets.QApplication.instance().quit()
            return
        QtCore.QTimer.singleShot(ms, tick)
    orig = QtWidgets.QApplication.exec

    def run(*a, **k):
        QtCore.QTimer.singleShot(500, tick)
        return orig()
    QtWidgets.QApplication.exec = run
    APP.qt_gui()
    if fails:
        msg = "\n".join(fails)
        print("::error::" + msg.replace("%", "%25").replace("\n", "%0A")[:3500], flush=True)
        os._exit(1)
    print("✔ ترجمة الشاشة تتبع نافذة اللعبة: التكبير والحجم والشاشة الثانية والتصغير والإغلاق", flush=True)
    APP._end_process(0)


def under_xvfb():
    """لينكس: شاشة وهمية فيها شاشتان متجاورتان ومدير نوافذ، ثم الفحص نفسه داخلها."""
    env = dict(os.environ, DISPLAY=":97", QT_QPA_PLATFORM="xcb", QT_SCREEN_SCALE_FACTORS="1;1.5", ARABIZER_XVFB="1")
    env.pop("WAYLAND_DISPLAY", None)
    x = subprocess.Popen(["Xvfb", ":97", "-noreset", "-screen", "0", "2560x800x24"], stderr=subprocess.DEVNULL)
    wm = None
    try:
        time.sleep(2)
        for a in (["L", "1280/300x800/200+0+0", "screen"], ["R", "1280/300x800/200+1280+0", "none"]):
            subprocess.run(["xrandr", "--setmonitor"] + a, env=env, check=True)
        wm = subprocess.Popen(["openbox"], env=env, stderr=subprocess.DEVNULL)
        time.sleep(1)
        return subprocess.run([sys.executable, os.path.abspath(__file__)], env=env, timeout=240).returncode
    finally:
        for p in (wm, x):
            if p:
                p.kill()


if __name__ == "__main__":
    if sys.argv[1:] == ["game"]:
        game()
    elif LINUX and not os.environ.get("ARABIZER_XVFB"):
        sys.exit(under_xvfb())
    elif WIN or LINUX:
        if WIN:
            os.environ.pop("QT_QPA_PLATFORM", None)
            os.environ["QT_SCALE_FACTOR"] = "1.5"  # كجهاز محمول بتكبير 150%
        main()
    else:
        print("ويندوز ولينكس فقط — تخطّي")
