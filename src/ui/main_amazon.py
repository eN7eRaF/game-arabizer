# @arabizer-part indent=8
# ================= تشغيل ألعاب Amazon Games: مكتبات Amazon التي تطلبها بعض ألعابه =================
# تنزل مع أول لعبة تُثبَّت (src/library/amazon_files.py). إن تعذرت حينها تُطلب هنا قبل التشغيل، ولا تمنع اللعب.
def amazon_before(self, p, then):
    """True إن بدأ تنزيل المكتبات، وthen() يكمل التشغيل بعده. مرة واحدة لكل لعبة في الجلسة."""
    tried = self.__dict__.setdefault("_amazon_tried", set())
    if p in tried or p in getattr(self, "launching", ()) or not amazon_game_for(p):
        return False
    tried.add(p)
    if amazon_sdk_ready():
        return False
    stop = threading.Event()
    self.play_hold(p, "ينزّل ملفات Amazon Games", stop)

    def finish():
        self.play_unhold(p)
        if stop.is_set():
            tried.discard(p)
            self.statusBar().showMessage("أُلغي التشغيل.", 6000)
            return
        then()

    def job():
        try:
            amazon_sdk()
        except Exception as ex:  # noqa — أكثر ألعابه تعمل بلا هذه المكتبات
            _diag("amazon sdk before play: %r" % ex)
        self.bridge.ui.emit(finish)
    threading.Thread(target=job, daemon=True).start()
    return True
