"""قارئ الشاشة على لينكس وستيم دك (واحتياط ويندوز): يُثبَّت كما يثبّته البرنامج، ويُقاس على هذا الجهاز، ويقرأ صورة
حقيقية في عمليته وحدها. يعمل في GitHub Actions على لينكس وويندوز (يحتاج إنترنت: ينزّل الحزم من PyPI)."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as H  # noqa: E402

if sys.platform == "darwin":
    print("لينكس وويندوز فقط — تخطّي")
    sys.exit(0)

home = H.fresh_home()
APP = H.load_app()
APP.rapidocr_auto_install(print)  # قد يكون مثبّتاً من فحص الواجهة قبله (البرنامج يثبّته في الخلفية): يُقاس فقط
assert APP.rapidocr_available(), "القارئ لم يُثبَّت أو لم يعمل"
st = APP._rapid_state()
print("القياس:", st)
for k in ("v6", "v3"):  # كلاهما يعمل ويقرأ صورة الفحص؛ أيهما أسرع يخص هذا الجهاز
    assert st[k].get("sec") and APP.rapid_pick(st[k], {}) == "v6", "%s: %s" % (k, st[k])
import cv2  # noqa: E402
import numpy as np  # noqa: E402

img = np.full((800, 1280, 3), (40, 60, 30), np.uint8)


def put(t, x, y):
    cv2.putText(img, t, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2, cv2.LINE_AA)


put("New Game", 960, 70)
put("Take this sword and leave", 70, 600)
put("the village before night.", 70, 645)
png = os.path.join(home, "قارئ.png")  # مسار بحروف عربية
with open(png, "wb") as f:
    f.write(cv2.imencode(".png", img)[1].tobytes())
for kind in ("v6", "v3"):
    APP.rapid_kind = lambda kind=kind: kind
    for i in range(2):
        t0 = time.time()
        got = [p["text"] for p in APP.ocr_image(png, "rapidocr")]
        print("%s: %.2fث ← %s" % (kind, time.time() - t0, got))
    assert "New Game" in got and "Take this sword and leave the village before night." in got, got
    p = APP._RapidReader._inst.p
    assert APP._RapidReader._inst.kind == kind
    APP._RapidReader.shut()
    assert p.poll() is not None, "عملية القارئ بقيت بعد إيقافها"
print("✔ قارئ الشاشة يُثبَّت ويُقاس ويقرأ، وعمليته تنتهي معه")
