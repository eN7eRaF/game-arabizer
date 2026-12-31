# @arabizer-part indent=8
# ================= تشغيل ألعاب Epic Games: دخول اللاعب يصل اللعبة قبل أن تبدأ، بلا مشغّل Epic =================
# الوسائط من src/library/epic_files.py. رمزها يصلح مرة واحدة ولدقائق، فتُطلب مع كل تشغيل ولا تُحفظ.
EPIC_ARGS_AGE = 180


def epic_args_take(self, p):
    t, args = self.__dict__.setdefault("_epic_args", {}).pop(p, (0, []))
    return args if time.time() - t < self.EPIC_ARGS_AGE else []


def epic_before(self, p, then):
    """يجهّز دخول اللعبة إلى Epic. True إن بدأ، وthen() يكمل التشغيل بعده. بلا اتصال: تعمل اللعبة ويُقال له ما ينقصها."""
    got = self.__dict__.setdefault("_epic_args", {})
    if time.time() - got.get(p, (0,))[0] < self.EPIC_ARGS_AGE:
        if not got[p][1]:  # بلا دخول: تمر مرة واحدة، والتشغيل التالي (بعد تثبيت ما ينقصها مثلاً) يطلبه من جديد
            del got[p]
        return False
    if p in getattr(self, "launching", ()):
        return False
    app = epic_game_for(p)[0]
    if not app or not store_account("epic"):
        return False
    e, stop = lib_get(p) or {}, threading.Event()
    self.play_hold(p, "يجهّز دخولك إلى Epic", stop)

    def finish(args, note):
        self.play_unhold(p)
        if stop.is_set():
            self.statusBar().showMessage("أُلغي التشغيل.", 6000)
            return
        if note:
            self.toast("تعمل «%s» بلا دخول إلى Epic" % (e.get("name") or game_name(p)),
                       note + " ما يحتاج حسابك، كاللعب مع الآخرين، قد لا يعمل.", "warn", [], 9000)
        got[p] = (time.time(), args)
        then()

    def job():
        args, note = [], ""
        try:
            if not plan_launch(e)["needs"]:  # ينقصها ما يُثبَّت أولاً: يعود التشغيل إلى هنا بعده
                args, note = epic_launch_args(app, stop.is_set)
        except DlStopped:
            pass
        except Exception as ex:  # noqa — لا يمنع اللعب أبداً
            _diag("epic launch args: %r" % ex)
            note = "تعذر الوصول إلى Epic الآن."
        self.bridge.ui.emit(lambda: finish(args, note))

    threading.Thread(target=job, daemon=True).start()
    return True
