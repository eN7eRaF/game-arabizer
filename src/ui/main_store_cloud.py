# @arabizer-part indent=8
# ================= الحفظ السحابي لألعاب GOG وEpic Games: قبل اللعب وبعده، والاختيار بين حفظين، وحالته في صفحة اللعبة =================
# المزامنة نفسها في src/library/cloud_sync.py. لا إشعار حين تنجح: حالتها في صفحة اللعبة. ولا تمنع اللعب إن تعطلت.
STORE_CLOUD_WAIT = 30  # ثوانٍ ننتظر فيها ردّ المتجر قبل اللعب. بعدها تبدأ اللعبة بحفظ الجهاز


def store_cloud_job(self, p):
    """سجل اللعبة إن كان حفظها يُزامَن من هنا: ثبّتها البرنامج من متجرها، والحساب مرتبط، والخيار مفعّل. وإلا None."""
    j = gog_job_for(p) or epic_job_for(p)
    if not j or not store_cloud_on(j["store"]) or not store_account(j["store"]) or not os.path.isdir(j.get("dest") or ""):
        return None
    return j if j["store"] == "gog" or epic_cloud_has(str(j["id"])) else None


def store_cloud_playing(self, p):
    return p in self.sessions


def play_hold(self, p, text, stop):
    """خطوة قبل التشغيل تعمل في الخلفية: زر اللعب يعرضها، ويلغيها اللاعب (stop)."""
    self.launching = getattr(self, "launching", set()) | {p}
    self.launch_wait = dict(getattr(self, "launch_wait", {}), **{p: {"t0": time.time(), "text": "", "stop": stop}})
    self.launch_ticker()
    if self.game_path == p:
        self.set_play_state(p, "starting")
    self.play_step(p, text)


def play_unhold(self, p):
    self.launching = self.launching - {p}
    self.launch_wait.pop(p, None)
    if self.game_path == p:
        self.set_play_state(p, "idle")


def save_return_before(self, p, then):
    """لعبة عادت ولها حفظ نُقل من بيئتها المحذوفة: يرجع في الخلفية قبل أول تشغيل. True إن بدأ، وthen() يكمل التشغيل بعده."""
    ok = self.__dict__.setdefault("_return_ok", set())
    if p in ok:
        ok.discard(p)
        return False
    if p in getattr(self, "launching", ()) or not env_return_waits(p):
        return False
    e, stop = lib_get(p) or {}, threading.Event()
    self.play_hold(p, "يرجع حفظك السابق", stop)

    def finish(err):
        self.play_unhold(p)
        if err:
            QtWidgets.QMessageBox.warning(self, "حفظ اللعبة السابق", err)
        elif stop.is_set():
            self.statusBar().showMessage("أُلغي التشغيل.", 6000)
        else:
            ok.add(p)
            then()

    def job():
        err = None
        try:
            env_return_now(e)
        except Exception as ex:  # noqa — لا تُشغَّل بلا حفظها
            err = friendly_error(ex)
        self.bridge.ui.emit(lambda: finish(err))
    threading.Thread(target=job, daemon=True).start()
    return True


def store_cloud_before(self, p, then):
    """ينزّل حفظ اللعبة قبل تشغيلها. True إن بدأت المزامنة، وthen() يكمل التشغيل بعدها."""
    ok = self.__dict__.setdefault("_cloud_ok", {})
    if time.time() - ok.pop(p, 0) < 600:  # زامن للتو، أو اختار اللاعب اللعب بلا مزامنة
        return False
    j = self.store_cloud_job(p)
    st = cloud_state(cloud_key(j)) if j else {}
    if not j or p in getattr(self, "launching", ()):
        return False
    if st.get("ok") is False and any(time.time() - x["t"] < GOG_CLOUD_INFO_AGE for x in (st.get("info") or {}).values()):
        return False
    e = lib_get(p) or {}
    stop, moving, ended = threading.Event(), [], []
    self.play_hold(p, "يزامن حفظك مع " + STORE_NAMES[j["store"]], stop)

    def say(text):
        moving.append(1)
        self.bridge.ui.emit(lambda: ended or self.play_step(p, text))

    def finish(r, err, late=False):
        if ended:
            return
        ended.append(1)
        off = stop.is_set()
        stop.set()  # ما بقي من مزامنة تأخرت لا يستبدل حفظاً واللعبة تعمل
        self.play_unhold(p)
        if off and not late:
            self.statusBar().showMessage("أُلغي التشغيل.", 6000)
            return
        if r and r["state"] == "conflict":
            self.store_cloud_pick(p, r, then)
            return
        if err:
            self.toast("تلعب الآن بحفظ هذا الجهاز", err + " يُزامن حفظك في المرة القادمة.", "warn", [], 9000)
        ok[p] = time.time()
        then()

    def job():
        r = err = None
        try:
            if not plan_launch(e)["needs"]:  # ينقصها ما يُثبَّت أولاً: يعود التشغيل إلى هنا بعده
                r = cloud_sync(cloud_key(j), e, j["dest"], stop=stop.is_set, say=say, busy=lambda: self.store_cloud_playing(p))
        except StoreError as ex:
            err = str(ex)
        self.bridge.ui.emit(lambda: finish(r, err))
    threading.Thread(target=job, daemon=True).start()
    QtCore.QTimer.singleShot(self.STORE_CLOUD_WAIT * 1000, lambda: moving or stop.is_set() or finish(
        None, "لم يرد %s في الوقت المناسب." % STORE_NAMES[j["store"]], True))
    return True


def store_cloud_after(self, p, tell=False):
    """يرفع الحفظ بعد إغلاق اللعبة، في الخلفية. tell: طلبه اللاعب بنفسه فتُقال له النتيجة."""
    j = self.store_cloud_job(p)
    now = self.__dict__.setdefault("_cloud_busy", set())
    if not j or p in now or (not tell and cloud_state(cloud_key(j)).get("ok") is False):
        return
    now.add(p)
    e = lib_get(p) or {}

    def job():
        r = err = None
        try:
            r = cloud_sync(cloud_key(j), e, j["dest"], busy=lambda: self.store_cloud_playing(p))
        except StoreError as ex:
            err = str(ex)
        self.bridge.ui.emit(lambda: done(r, err))

    def done(r, err):
        now.discard(p)
        name, shop = e.get("name") or game_name(p), STORE_NAMES[j["store"]]
        state = (r or {}).get("state")
        if state == "conflict":
            if tell:
                self.store_cloud_pick(p, r)
            else:
                self.toast("حفظ «%s» مختلف في السحابة" % name, "تغيّر على جهاز آخر أيضاً. لم يُستبدل شيء.", "warn",
                           [("اختر الحفظ", lambda: self.store_cloud_pick(p, r))], 20000)
        elif tell:
            text = err or {"up": "رُفع حفظك إلى %s." % shop, "down": "نزل حفظك من %s." % shop, "ok": "حفظك هنا وفي %s متطابق." % shop,
                           "none": "لا يعرف البرنامج مكان حفظ هذه اللعبة بعد."}[state]
            self.toast("الحفظ السحابي", text, "warn" if err or state == "none" else "ok")
        elif err:
            self.statusBar().showMessage("لم يُرفع حفظ «%s»: %s" % (name, err), 10000)
        elif state == "up":
            self.statusBar().showMessage("رُفع حفظ «%s» إلى %s." % (name, shop), 6000)
        self.store_cloud_shown(p)
    threading.Thread(target=job, daemon=True).start()


def store_cloud_shown(self, p):
    """تغيّرت حالة الحفظ: تُحدَّث الصفحة المفتوحة."""
    if self.game_path == p and self.pages.currentIndex() == PAGE_GAME_SETTINGS:
        self.open_game_settings(p, "run")
    elif self.game_path == p and self.pages.currentIndex() == 4:
        self.open_game(p)


def store_cloud_pick(self, p, r, then=None):
    """يختار اللاعب أي حفظ يبقى، ثم then() إن كان يريد اللعب."""
    j = self.store_cloud_job(p)
    if not j:
        return then and then()
    e = lib_get(p) or {}
    got = []

    def choose(keep):
        def ok():
            back = got[0].get("backup")
            if back:
                self.toast("نُسخ الحفظ الآخر احتياطياً", "إن احتجته: افتح المجلد.", tone="info",
                           actions=[("افتح المجلد", lambda: self.open_folder(back))])
            self.store_cloud_shown(p)
            play()
        self.install_runtime_ui(lambda _pr, _st: got.append(cloud_sync(
            cloud_key(j), e, j["dest"], keep, busy=lambda: self.store_cloud_playing(p))), "الحفظ السحابي",
            "⏳ ينسخ حفظك احتياطياً ثم يزامنه…", ok, title="الحفظ السحابي")

    def play():
        if then:
            self._cloud_ok[p] = time.time()
            then()
    return self.save_pick_dialog(
        e.get("name") or game_name(p), r["here"], r["cloud"], choose,
        "ينسخ البرنامج الحفظ الذي سيُستبدل احتياطياً قبل أي تغيير، على هذا الجهاز كان أو في السحابة.",
        ("العب بلا مزامنة", play, "تلعب بحفظ هذا الجهاز، ولا يتغير شيء في السحابة") if then else None)


def store_cloud_text(self, p):
    """حالة الحفظ السحابي بجملة، أو "" إن لم يكن للعبة حفظ سحابي."""
    j = self.store_cloud_job(p)
    st = cloud_state(cloud_key(j)) if j else {}
    if not st.get("ok"):
        return ""
    if st.get("need") == "conflict":
        return "مختلف عن السحابة، وينتظر اختيارك"
    last = "آخر مزامنة %s" % fmt_ago(st["t"]) if st.get("t") else ""
    if st.get("need"):
        return "لم تكتمل آخر محاولة" + ("، و" + last if last else "")
    return last or "يُزامن حين تلعب"


def store_cloud_probe(self, p):
    """أول مرة تُفتح فيها صفحة اللعبة: هل لها حفظ سحابي؟ يُسأل المتجر في الخلفية ثم يظهر سطره."""
    j = self.store_cloud_job(p)
    seen = self.__dict__.setdefault("_cloud_probed", set())
    if not j or p in seen or "ok" in cloud_state(cloud_key(j)):
        return
    seen.add(p)
    e = lib_get(p) or {}

    def job():
        try:
            cloud_probe(cloud_key(j), e, j["dest"])
        except Exception as ex:  # noqa — يُسأل ثانية في التشغيل القادم للبرنامج أو عند اللعب
            _diag("gog cloud probe: %r" % ex)
        if cloud_state(cloud_key(j)).get("ok"):
            self.bridge.ui.emit(lambda: self.store_cloud_shown(p))
    threading.Thread(target=job, daemon=True).start()


def store_cloud_row(self, p, j):
    """صف «الحفظ السحابي» في إعدادات اللعبة، أو None إن لم يكن لها."""
    text = self.store_cloud_text(p)
    if not text:
        self.store_cloud_probe(p)
        return None
    back = cloud_backups(cloud_key(j))
    now = button("اختر الحفظ…" if cloud_state(cloud_key(j)).get("need") == "conflict" else "زامن الآن", "pillBtn",
                 lambda: self.store_cloud_now(p))
    now.setAccessibleName("storeCloudNow")
    return self.set_row("الحفظ السحابي", "\u200f" + text + ". ينزل قبل اللعب ويُرفع بعده.", self.set_ctl(*(
        [button("النسخ الاحتياطية", "pillBtn", lambda: self.open_folder(back))] if back else []), now))


def store_cloud_now(self, p):
    if self.store_cloud_playing(p):
        self.toast("اللعبة تعمل الآن", "يُزامن حفظها وحده بعد أن تغلقها.", "warn")
        return
    j = self.store_cloud_job(p)
    self.statusBar().showMessage("يزامن حفظك مع %s…" % STORE_NAMES[j["store"]] if j else "", 20000)
    self.store_cloud_after(p, True)


def store_cloud_toggle(self, kind, on):
    c = load_cfg()
    c[kind + "_cloud"] = cfg[kind + "_cloud"] = bool(on)
    save_cfg(c)


def close_after_cloud(self, p, until):
    """يغلق البرنامج بعد أن يُرفع حفظ اللعبة، وينتظره دقيقة على الأكثر."""
    QtCore.QTimer.singleShot(1500, lambda: self.close_after_cloud(p, until)
                             if p in self.__dict__.get("_cloud_busy", ()) and time.time() < until else self.close())
