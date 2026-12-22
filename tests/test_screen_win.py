"""ترجمة الشاشة على ويندوز: قارئ النصوص المدمج (Windows OCR) يقرأ صورة حقيقية بلا تنزيل أي شيء.
يعمل في GitHub Actions على ويندوز (يحتاج PySide6 لرسم الصورة فقط)."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as H  # noqa: E402

if os.name != "nt":
    print("ويندوز فقط — تخطّي")
    sys.exit(0)

home = H.fresh_home()
APP = H.load_app()
os.environ.pop("QT_QPA_PLATFORM", None)  # الوضع «بلا شاشة» على ويندوز قد لا يحمّل الخطوط فتخرج الصورة بلا نص
from PySide6 import QtCore, QtGui  # noqa: E402

app = QtGui.QGuiApplication([])
png = os.path.join(home, "win-ocr.png")
img = QtGui.QImage(1280, 720, QtGui.QImage.Format.Format_RGB32)
img.fill(QtGui.QColor(30, 60, 40))
p = QtGui.QPainter(img)
p.fillRect(40, 440, 1200, 250, QtGui.QColor(10, 10, 25))
f = QtGui.QFont("Arial")
f.setPixelSize(30)
p.setFont(f)
p.setPen(QtGui.QColor(255, 255, 255))
p.drawText(QtCore.QPoint(70, 500), "Welcome to the village, traveler. The elder has")
p.drawText(QtCore.QPoint(70, 545), "been waiting for you since the morning.")
p.drawText(QtCore.QPoint(960, 70), "New Game")
p.drawText(QtCore.QPoint(960, 120), "Options")
p.end()
assert img.save(png), "تعذّر حفظ صورة الفحص"
white = sum(1 for x in range(70, 700, 3) for y in range(470, 550, 3) if QtGui.QColor(img.pixel(x, y)).red() > 200)
print("بكسلات النص في الصورة:", white)
assert white > 50, "الصورة خرجت بلا نص (مشكلة خطوط في الفحص لا في القارئ)"

be, why = APP.screen_backend()
# RapidOCR إن ثُبّت (يثبّته البرنامج في الخلفية)، وإلا القارئ المدمج
assert be in ("winocr", "rapidocr"), "محرك القراءة على ويندوز: %s %s" % (be, why)
if be == "rapidocr":
    t0 = time.time()
    rp = [x["text"] for x in APP.ocr_image(png, "rapidocr", "en")]
    print("RapidOCR: %.2fث ← %s" % (time.time() - t0, rp))
    assert "village" in " | ".join(rp).lower() and "options" in " | ".join(rp).lower(), rp
be = "winocr"  # القارئ المدمج يبقى احتياطاً: يُفحص دائماً
t0 = time.time()
paras = APP.ocr_image(png, be, "en")
t1 = time.time()
paras2 = APP.ocr_image(png, be, "en")
t2 = time.time()
texts = [x["text"] for x in paras]
raw = APP._WinOcr.call({"cmd": "ocr", "path": os.path.abspath(png), "lang": "en-US"})
print("لغات القارئ في هذا الجهاز:", APP._WinOcr._inst.langs, "| الرد الخام:", str(raw)[:600])
print("Windows OCR: أول قراءة %.2fث (مع تشغيل الأداة)، الثانية %.2fث ← %s" % (t1 - t0, t2 - t1, texts))
joined = " | ".join(texts).lower()
assert "village" in joined and "options" in joined, texts
dlg = [x for x in paras if "village" in x["text"].lower()][0]
assert "morning" in dlg["text"].lower(), "سطرا الحوار يجب أن يكونا فقرة واحدة: %s" % texts
assert dlg["y"] > 400, dlg
assert APP._WinOcr._inst is not None and APP._WinOcr._inst.p.poll() is None, "الأداة الدائمة يجب أن تبقى تعمل"
assert [x["text"] for x in paras2] == texts
print("✔ ترجمة الشاشة على ويندوز: القارئ المدمج يعمل بلا تنزيل")
APP._WinOcr._inst.close()
