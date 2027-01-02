# @arabizer-part indent=0
# ---------------- قراءة صفحة عامة تُرسم بـ JavaScript، بلا نافذة ولا حساب ----------------
def web_read_main(argv):
    """argv[0] = JSON {url, js, wait}: تُفتح الصفحة بملف متصفح مؤقت فارغ (لا كوكيز ولا دخول)، ويُعاد js حتى يعطي نصاً يثبت
    مرتين. تطبع {"text": …} مرة واحدة، فارغاً إن انتهت المهلة أو لم تُفتح الصفحة."""
    args = json.loads(argv[0])
    os.environ["QT_QPA_PLATFORM"] = "offscreen"  # لا نافذة ولا أيقونة في الـDock
    from PySide6 import QtCore, QtWidgets, QtWebEngineCore as C, QtWebEngineWidgets as W
    app = QtWidgets.QApplication([sys.argv[0]])
    prof = C.QWebEngineProfile(app)
    page = C.QWebEnginePage(prof, app)
    page.setAudioMuted(True)
    view = W.QWebEngineView()
    view.setPage(page)
    view.resize(1400, 5000)  # الصور والصفوف البعيدة تُرسم حين تدخل المشهد
    view.show()
    st, end = {"last": "", "out": False}, time.time() + args.get("wait", 40)

    def finish(text):
        if not st["out"]:
            st["out"] = True
            print(json.dumps({"text": text}, ensure_ascii=False), flush=True)
            os._exit(0)  # إغلاق QtWebEngine المعتاد قد ينهار بعد اكتمال العمل

    def got(text):
        if text and text == st["last"]:
            return finish(text)
        st["last"] = text or ""
        if time.time() > end:
            return finish("")
        QtCore.QTimer.singleShot(1500, look)

    def look():
        page.runJavaScript(args["js"], 0, got)
    page.loadFinished.connect(lambda ok: ok or QtCore.QTimer.singleShot(3000, lambda: st["last"] or finish("")))
    QtCore.QTimer.singleShot(1500, look)
    QtCore.QTimer.singleShot(int((args.get("wait", 40) + 5) * 1000), lambda: finish(""))
    view.load(QtCore.QUrl(args["url"]))
    return app.exec()
