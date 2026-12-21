# -*- coding: utf-8 -*-
"""ترجمة الشاشة فوق لعبة بملء الشاشة على الماك: نوافذ حقيقية (cocoa) وتصوير وقراءة حقيقيان.

عملية مستقلة تمثّل اللعبة وتقلّد ما تفعله الألعاب فعلاً:
  wine      نافذة بلا إطار بحجم الشاشة، ومستواها 26 ما دامت نشطة (winemac.drv: NSStatusWindowLevel + 1)
  captured  اللعبة غيّرت دقة الشاشة: المستوى CGShieldingWindowLevel() + 1
  native    ملء الشاشة الأصلي في الماك (مساحة خاصة باللعبة)
يعمل في GitHub Actions على الماك (يحتاج PySide6)."""
import ctypes as C
import json
import os
import subprocess
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as H  # noqa: E402

if sys.platform != "darwin":
    print("ماك فقط — تخطّي")
    sys.exit(0)

os.environ["QT_QPA_PLATFORM"] = "cocoa"
LINES = ["The elder has been waiting for you", "Take this sword and leave the village"]
GAME_BG = (0, 150, 60)


def game():
    """نافذة «اللعبة»: تستقبل الأوامر سطراً سطراً من stdin."""
    import threading
    APP = H.load_app()
    from PySide6 import QtCore, QtGui, QtWidgets
    app = QtWidgets.QApplication([])
    app.setQuitOnLastWindowClosed(False)

    class Bus(QtCore.QObject):
        cmd = QtCore.Signal(str)

    class Game(QtWidgets.QWidget):
        n = 0

        def paintEvent(self, ev):
            p = QtGui.QPainter(self)
            p.fillRect(self.rect(), QtGui.QColor(*GAME_BG))
            f = QtGui.QFont("Helvetica")
            f.setPixelSize(30)
            p.setFont(f)
            p.setPen(QtGui.QColor(255, 255, 255))
            p.drawText(80, int(self.height() * 0.6), LINES[self.n])
            p.end()
    w = Game()
    w.setWindowTitle("Fake Game")
    if sys.argv[2] != "native":
        w.setWindowFlags(QtCore.Qt.WindowType.FramelessWindowHint)
    w.setGeometry(app.primaryScreen().geometry())
    w.show()
    o = APP._ObjC.get()

    def level(n):
        win = C.c_void_p(o.send(C.c_void_p(int(w.winId())), "window", C.c_void_p))
        o.send(win, "setLevel:", None, (C.c_long,), n)
        o.send(win, "orderFrontRegardless", None)

    def on(c):
        if c == "wine":
            level(26)
        elif c == "captured":
            cg = C.cdll.LoadLibrary("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
            print("capture", cg.CGCaptureAllDisplays(), flush=True)
            level(cg.CGShieldingWindowLevel() + 1)
        elif c == "native":
            w.showFullScreen()
        elif c == "text":
            w.n = 1
            w.update()
        elif c == "minimize":
            level(0)
            w.hide()
        elif c == "back":
            w.show()
            level(26)
        elif c == "quit":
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
    home = H.fresh_home("arabizer-screen-mac-")
    APP = H.load_app()
    H.patch_offline_translation(APP)
    from PySide6 import QtCore, QtGui, QtWidgets
    fails, boxes = [], []
    for k in ("information", "warning", "critical", "question"):
        setattr(QtWidgets.QMessageBox, k, staticmethod(lambda *a, **kw: boxes.append(str(a[1:3]))))
    QtWidgets.QMessageBox.exec = lambda self: (boxes.append(self.text()), 0)[1]
    QtWidgets.QDialog.exec = lambda self: (boxes.append(self.windowTitle()), 0)[1]

    def raw():
        return APP._MacHelper.call({"cmd": "windows"}).get("windows") or []

    def order(pid):
        """(ترتيب الطبقة، ترتيب اللعبة) من الأمام للخلف، ومستوى كل منهما."""
        ov = gm = None
        for i, x in enumerate(raw()):
            if x["pid"] == os.getpid() and x["layer"] >= 1000 and ov is None:
                ov = (i, x["layer"])
            if x["pid"] == pid and x["w"] >= 600 and gm is None:
                gm = (i, x["layer"])
        return ov, gm

    def seen(s, match=False):
        """هل صندوق الترجمة ظاهر فعلاً في لقطة الشاشة كلها؟ (match: هل لونه لون اللعبة المجاور له؟)"""
        fp = os.path.join(home, "full.png")
        r = subprocess.run(["screencapture", "-x", "-t", "png", fp], capture_output=True, text=True)
        img = QtGui.QImage(fp)
        if img.isNull() or not s.overlay.items:
            return "بلا صورة (%s) أو بلا ترجمة" % r.stderr.strip()
        scr = QtGui.QGuiApplication.primaryScreen().geometry()
        k = img.width() / float(scr.width())
        b, g = s.overlay.items[0]["rect"], s.overlay.geometry()
        c = img.pixelColor(int((g.x() + b.left() + 8) * k), int((g.y() + b.center().y()) * k))
        c = (c.red(), c.green(), c.blue())
        if match:
            o = img.pixelColor(int((g.x() + b.left() + 8) * k), int((g.y() + b.bottom() + 40) * k))
            o = (o.red(), o.green(), o.blue())
            return True if max(abs(i - j) for i, j in zip(c, o)) <= 6 else "الصندوق %s واللعبة %s" % (c, o)
        return True if max(c) < 90 else "لون الشاشة مكان الترجمة %s (لون اللعبة %s)" % (c, GAME_BG)

    def until(f, sec):
        t = time.time() + sec
        while time.time() < t:
            if f():
                return
            yield 200

    def scenario(w, mode):
        def bad(m):
            fails.append("[%s] %s" % (mode, m))
            print("✘ [%s] %s" % (mode, m), flush=True)
        g = subprocess.Popen([sys.executable, os.path.abspath(__file__), "game", mode], stdin=subprocess.PIPE, text=True)

        def tell(c):
            g.stdin.write(c + "\n")
            g.stdin.flush()
        try:
            win = []
            yield from until(lambda: win.extend(x for x in APP.list_windows() if x["pid"] == g.pid) or win, 25)
            if not win:
                bad("نافذة اللعبة لم تظهر: %s" % raw())
                return
            w.screen_start(win=win[0])  # اللعبة ليست نشطة بعد: كما يبدأ المستخدم من البرنامج
            s = w.screen
            s.overlay.adapt = False  # صندوق أسود: يُميَّز عن لون اللعبة في لقطة الشاشة
            yield from until(lambda: s.overlay.items, 40)
            print("[%s] قبل ملء الشاشة: %d ترجمة، خطأ: %s" % (mode, len(s.overlay.items), s.last_err), flush=True)
            tell(mode)  # يرجع المستخدم للعبة
            yield 3000
            rows = [(x["owner"], x["layer"], x["w"], x["h"]) for x in raw()][:12]
            print("[%s] النوافذ: %s" % (mode, json.dumps(rows, ensure_ascii=False)), flush=True)
            front = APP.list_windows()
            if not front or front[0]["pid"] != g.pid:
                bad("الاختصار داخل اللعبة يختار نافذة أخرى: %s" % (front[:1],))
            tell("text")  # سطر حوار جديد
            yield 9000
            if not s.alive or w.screen is not s:
                bad("توقفت ترجمة الشاشة: " + w.statusBar().currentMessage())
                return
            ov, gm = order(g.pid)
            print("[%s] الطبقة %s اللعبة %s | %s" % (mode, ov, gm, [p["src"] for p in s.paras]), flush=True)
            if not ov or not gm or ov[0] > gm[0]:
                bad("الطبقة ليست فوق اللعبة: %s / %s" % (ov, gm))
            if not any("sword" in p["src"] for p in s.paras) or not s.overlay.items:
                bad("السطر الجديد لم يُترجم: %s (%s)" % ([p["src"] for p in s.paras], s.last_err))
            v = seen(s)
            print("[%s] ظاهرة في لقطة الشاشة: %s" % (mode, v), flush=True)
            if v is not True and mode != "captured":
                bad("الترجمة لا تظهر على الشاشة: %s" % v)
            if v is True and mode != "captured":  # الخلفية التلقائية تطابق لون اللعبة كما يظهر على الشاشة
                # ما سبق كان صندوق الحوار الداكن (الافتراضي)؛ وهذا خيار «بلون خلفية النص في اللعبة»
                s.overlay.adapt, s.overlay.calm = True, False
                s.render()
                s.overlay.repaint()
                yield 600
                v = seen(s, True)
                print("[%s] لون الخلفية التلقائي: %s" % (mode, v), flush=True)
                if v is not True:
                    bad("لون الخلفية التلقائي لا يطابق اللعبة: %s" % v)
            if mode == "wine":  # خرج من اللعبة مؤقتاً (⌘Tab / مساحة أخرى) ثم عاد
                tell("minimize")
                yield 8000
                if not s.alive:
                    bad("توقفت الترجمة حين غابت النافذة مؤقتاً")
                    return
                if s.overlay.items:
                    bad("الترجمة بقيت على سطح المكتب بعد غياب اللعبة")
                tell("back")
                yield from until(lambda: s.overlay.items, 15)
                if not s.overlay.items:
                    bad("الترجمة لم تعد بعد الرجوع للعبة")
                tell("quit")  # إغلاق حقيقي ← تنتهي وحدها
                yield from until(lambda: not s.alive, 15)
                if s.alive:
                    bad("أُغلقت اللعبة وبقيت الترجمة تعمل")
        finally:
            if w.screen is not None:
                w.screen_stop()
            g.kill()
            g.wait()

    def steps():
        yield from until(lambda: getattr(APP.qt_gui, "main", None) and APP.qt_gui.main.isVisible(), 40)
        w = APP.qt_gui.main
        print("إذن تسجيل الشاشة:", APP.mac_screen_access(), "| الشاشة:",
              QtGui.QGuiApplication.primaryScreen().geometry(), flush=True)
        APP.mac_screen_access = lambda request=False: True
        w.showMinimized()
        for mode in ("wine", "native", "captured"):
            yield from scenario(w, mode)
            yield 2500
    gen = steps()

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
    try:
        print(open(os.path.join(home, ".game_arabizer", "logs", "screen.log"), encoding="utf-8").read()[-5000:])
    except OSError:
        pass
    print("نوافذ منبثقة:", boxes)
    if fails:
        msg = "\n".join(fails)
        print("::error::" + msg.replace("%", "%25").replace("\n", "%0A")[:3500], flush=True)
        os._exit(1)
    print("✔ ترجمة الشاشة تبقى تعمل وظاهرة فوق لعبة بملء الشاشة على الماك", flush=True)
    os._exit(0)


if __name__ == "__main__":
    game() if sys.argv[1:2] == ["game"] else main()
