# @arabizer-part indent=8
# ================= الدخول من الموقع الرسمي + متجر F95zone (المتصفح في عملية مستقلة) =================
def web_ready(self, ask=True):
    """المتصفح المدمج مثبت؟ إن لم يكن: يعرض تثبيته (مرة واحدة) ثم إعادة التشغيل. ask=False: بلا سؤال."""
    if web_engine_installed():
        return True
    if not ask or QtWidgets.QMessageBox.question(
            self, "المتصفح المدمج",
            "صفحات الدخول الرسمية ومتجر F95zone تُفتح بمتصفح مدمج يحتاج إضافة (مرة واحدة، حوالي 150 ميغابايت).\n"
            "تثبيتها الآن؟ سيُعاد تشغيل البرنامج بعدها.") != QtWidgets.QMessageBox.StandardButton.Yes:
        return False
    self.install_runtime_ui(lambda pr, st: install_web_engine(pr, st), "المتصفح المدمج",
                            "⏳ تثبيت المتصفح المدمج...", lambda: self.restart_new_version(), title="المتصفح المدمج")
    return False


def web_spawn(self, args, on_event, on_exit, safe=False, flag="--web"):
    """يشغّل نافذة المتصفح في عملية مستقلة (انهيارها لا يُسقط البرنامج). on_event(dict) لكل سطر JSON."""
    pr = QtCore.QProcess(self)
    env = QtCore.QProcessEnvironment()
    for k_, v_ in web_helper_env(safe).items():
        env.insert(k_, v_)
    env.insert("ARABIZER_NO_REDIRECT", "1")
    pr.setProcessEnvironment(env)
    buf = {"b": b"", "events": 0, "err": b""}

    def out():
        buf["b"] += bytes(pr.readAllStandardOutput().data())
        while b"\n" in buf["b"]:
            ln, buf["b"] = buf["b"].split(b"\n", 1)
            try:
                ev = json.loads(ln.decode("utf-8", "replace"))
            except ValueError:
                continue
            buf["events"] += 1
            try:
                on_event(ev)
            except Exception as ex:  # noqa
                _diag("web event: %r" % ex)

    def err():
        buf["err"] = (buf["err"] + bytes(pr.readAllStandardError().data()))[-6000:]

    def fin(code, status):
        out()
        crashed = status == QtCore.QProcess.ExitStatus.CrashExit or code not in (0,)
        if crashed:
            try:
                os.makedirs(os.path.join(CACHE_DIR, "logs"), exist_ok=True)
                with open(os.path.join(CACHE_DIR, "logs", "web_helper.log"), "w" if not safe else "a",
                          encoding="utf-8") as f:  # المحاولتان معاً (العادية ثم الآمنة)
                    f.write("=== %s exit=%s status=%s safe=%s\n%s\n" % (VERSION, code, status, safe,
                                                                      buf["err"].decode("utf-8", "replace")))
            except OSError:
                pass
            tel_capture_msg("انهيار المتصفح المدمج (exit=%s%s)" % (code, ", safe" if safe else ""), level="error",
                            tags={"kind": "web_helper", "safe": safe},
                            extra={"stderr": buf["err"].decode("utf-8", "replace")[-5000:]},
                            fingerprint="web:%s:%s" % (status, safe))
        on_exit(crashed, buf["events"])
    pr.readyReadStandardOutput.connect(out)
    pr.readyReadStandardError.connect(err)
    pr.finished.connect(fin)
    script = os.path.abspath(sys.modules[__name__].__file__) if __name__ in sys.modules else os.path.abspath(sys.argv[0])
    pr.start(sys.executable, [script, flag, json.dumps(args, ensure_ascii=False)])
    if flag == "--web":
        self.web_procs = [x for x in getattr(self, "web_procs", []) if self.web_alive(x)] + [pr]
    return pr


def web_alive(self, pr):
    """عملية المتصفح هذه ما زالت تعمل (أو تبدأ)؟"""
    try:
        return pr is not None and pr.state() != QtCore.QProcess.ProcessState.NotRunning
    except RuntimeError:
        return False


def web_open(self):
    """نافذة من المتصفح المدمج مفتوحة الآن (غير دردشة Steam)؟"""
    return any(self.web_alive(x) for x in getattr(self, "web_procs", []))


def web_send(self, pr, **cmd):
    try:
        if pr is not None and pr.state() == QtCore.QProcess.ProcessState.Running:
            pr.write((json.dumps(cmd) + "\n").encode("utf-8"))
    except RuntimeError:
        pass


def web_login(self, kind):
    """Steam وF95zone (وGOG وEpic Games وitch.io في store_login): صفحة الدخول الرسمية في نافذة مستقلة؛
    بعد الدخول (والتحقق) يُربط الحساب تلقائياً. يعيد True إن رُبط."""
    if not self.web_ready():
        return None
    dlg = QtWidgets.QProgressDialog("🔒 ادخل في نافذة %s التي فُتحت (صفحة المنصة الرسمية — البرنامج لا يرى كلمة المرور).\n"
                                    "تُغلق وحدها بعد الدخول." % STORE_NAMES.get(kind, kind), "إلغاء", 0, 0, self)
    dlg.setWindowTitle("الدخول إلى %s" % STORE_NAMES.get(kind, kind))
    dlg.setMinimumWidth(480)
    dlg.setWindowModality(Qt.WindowModality.WindowModal)
    state = {"res": None, "done": None, "err": None}
    loop = QtCore.QEventLoop()

    def link(res):
        def job():
            try:
                k = res.get("kind")
                if k == "steam":
                    acc, n = steam_link(res["steamid"], (store_account("steam") or {}).get("key", ""), cookie=res["cookie"])
                    state["done"] = "✔ دخلت إلى Steam%s: %d لعبة" % ((" «%s»" % acc["name"]) if acc.get("name") else "", n)
                elif k == "f95":
                    c = load_cfg()
                    c["f95_cookie"] = res["cookie"]
                    save_cfg(c)
                    state["done"] = "✔ تم الدخول إلى F95zone"
            except Exception as ex:  # noqa
                state["err"] = str(ex) if isinstance(ex, StoreError) or re.search(r"[؀-ۿ]", str(ex)) else friendly_error(ex)
            self.bridge.ui.emit(loop.quit)
        dlg.setLabelText("⏳ دخلت بحسابك. جارٍ جلب ألعابك...")
        threading.Thread(target=job, daemon=True).start()

    def got(res):
        state["res"] = res
        link(res)

    def ended(crashed):
        if crashed:
            state["err"] = "تعذر فتح نافذة المتصفح المدمج (التفاصيل في logs/web_helper.log) — استخدم «الإبلاغ عن مشكلة»."
        loop.quit()
    page = self.web_login_page(kind, got, ended)
    dlg.canceled.connect(loop.quit)  # الدخول من المتصفح فقط: «إلغاء» يغلق نافذة الدخول
    dlg.show()
    loop.exec()
    dlg.close()
    if state["res"] is None:
        self.web_page_close(page)
    if state["err"]:
        QtWidgets.QMessageBox.warning(self, "الدخول إلى %s" % STORE_NAMES.get(kind, kind), state["err"])
        return False
    if state["done"]:
        self.toast(state["done"], "ألعابك الآن في المكتبة، والتي ليست على جهازك في «غير مثبتة»." if kind != "f95" else "",
                   actions=(("اعرضها", lambda: self.stores_open(kind)),) if kind != "f95" else ())
        self.accounts_after_link()
        return True
    return False


# ---------- متجر F95zone ----------
def open_f95_store(self, url=None, pick=False, game=None):
    """صفحة «آخر التحديثات» الرسمية في F95zone بكل فلاترها في نافذة مستقلة: ما تنزّله من صفحة لعبة يُحفظ
    ويظهر في التنزيلات ثم يُثبَّت ويُضاف لمكتبتك تلقائياً. game: لعبة فُتحت الصفحة من بطاقة باتشاتها، فما يُنزَّل باتشاً فهو لها."""
    if not self.web_ready():
        return
    e = lib_get(game) or {} if game else {}
    fg = {"path": game, "name": e.get("name") or game_name(game), "tid": upd_f95_thread(e.get("page_url")) or ""} if game else None
    pr = getattr(self, "f95_proc", None)
    if pr is not None and pr.state() == QtCore.QProcess.ProcessState.Running:
        self.web_send(pr, cmd="open", url=url or F95_STORE, pick=pick, owned=f95_lib_threads(), web_hosts=dl_web_hosts(), for_game=fg)
        return
    self.dl_boot()
    self.web_dls = getattr(self, "web_dls", {})

    def cookie(ev):
        if ev.get("f95_cookie"):  # سجّل دخوله في نافذة المتجر: نحفظ الجلسة ويظهر زر المتجر
            c = load_cfg()
            first = not c.get("f95_cookie")
            if c.get("f95_cookie") != ev["f95_cookie"]:
                c["f95_cookie"] = ev["f95_cookie"]
                save_cfg(c)
                if first:
                    self.toast("✔ تم الدخول إلى F95zone", "صار متجر F95zone في «المتاجر».")
                    self.accounts_after_link()
    args = {"mode": "store", "url": url or F95_STORE, "home": F95_STORE, "title": "F95zone",
            "owned": f95_lib_threads(), "web_hosts": dl_web_hosts(), "size": [1100, 760] if pick else [1280, 860],
            "pick": pick, "for_game": fg, "note": "نزّل الباتش من الصفحة، والبرنامج يكمل تركيبه" if game else
            "اختر رابط التنزيل، والبرنامج يكمل التثبيت" if pick else
            "⬇ ما تنزّله من صفحة لعبة يُثبَّت ويُضاف لمكتبتك تلقائياً"}
    self.web_dl_window("f95_proc", args, "F95zone", cookie)


def web_dl_window(self, attr, args, name, on_other=None, on_end=None):
    """نافذة متصفح يُلتقط ما يُنزَّل منها. attr: أين تُحفظ عمليتها. on_other: أحداثها غير التنزيل. on_end: بعد إغلاقها."""
    st = {"safe": False}

    def on_event(ev):
        if ev.get("dl"):
            self.web_dl_event(ev, attr)
        elif on_other:
            on_other(ev)

    def on_exit(crashed, n):
        for k in [k for k, x in self.web_dls.items() if x.proc == attr]:
            dl_update(k, status="error", err="أُغلقت نافذة %s قبل اكتمال التنزيل" % name)
            self.web_dls.pop(k, None)
        self.ops_refresh()
        if crashed and not st["safe"] and n <= 1:
            st["safe"] = True
            setattr(self, attr, self.web_spawn(args, on_event, on_exit, safe=True))
            return
        if crashed:
            self.toast("تعذر فتح نافذة %s" % name, "التفاصيل في logs/web_helper.log — استخدم «الإبلاغ عن مشكلة».", tone="warn")
        if on_end:
            on_end()
    setattr(self, attr, self.web_spawn(args, on_event, on_exit))


def web_dl_event(self, ev, attr):
    """تنزيل بدأ في نافذة المتصفح أو تقدّم أو انتهى. باتش: ev["src"] مصدره، وev["game"] لعبته إن فُتحت صفحته من بطاقتها."""
    d = ev.get("dl")
    kmap = self.__dict__.setdefault("_upd_keymap", {})  # مفتاح نافذة F95 ← مفتاح تحديث لعبة في المكتبة
    key = kmap.get(ev.get("key"), ev.get("key"))
    game = (ev.get("game") or f95_lib_game(ev["id"]) or "?") if ev.get("patch") else None
    host = urllib.parse.urlparse(ev.get("url") or "").hostname or ""
    # تحديث للعبة نفسها ينتظر ملفه من المتصفح: الملف الذي وصل هو تحديثها، إلا الباتش فله سجله
    upd = None if ev.get("patch") or d not in ("start", "handoff") else next(
        (j for k, j in dl_load().items() if k.startswith("f95:%s@" % ev["id"]) and j.get("update_of") and j.get("status") == "browser"), None)
    if d == "start":
        if upd:  # زر «تحديث» في صفحة اللعبة: النسخة الجديدة إلى مجلدها الخاص (لا فوق القديمة)
            kmap[ev["key"]] = key = upd["key"]
        g = {"store": ev.get("store") or "f95", "id": ev["id"], "key": key, "title": upd["title"] if upd else ev["title"], "url": ev["url"]}
        dl_enqueue(g)
        dl_update(key, status="downloading", ver=(upd or {}).get("ver") or ev.get("ver") or None, ext_url=ev["url"],
                  ext_host=host, web=True, direct=None, patch_for=game, patch_src=ev.get("src"))
        if (dl_load().get(key) or {}).get("relink"):
            dl_update(key, relink=None)
        # إيقاف/استئناف/إلغاء من صفحة التنزيلات يصل لعملية المتصفح كأمر (كان True فتعطّل «إلغاء»: Sentry APP-1)
        self.web_dls[key] = _WebDl(self, ev["key"], attr)
        self.web_dl_told(ev["title"], game, "يتنزّل الآن من F95zone — تابعه في «التنزيلات»، وسيُثبَّت تلقائياً.")
        self.ops_refresh()
    elif d == "handoff":  # المتصفح وصل إلى الملف: محرك البرنامج ينزّله (أجزاء، استئناف، يصمد عند إغلاق الـ VPN)
        f = ev["file"]
        if upd:
            kmap[ev["key"]] = key = upd["key"]
        title = upd["title"] if upd else ev["title"]
        dl_enqueue({"store": ev.get("store") or "f95", "id": ev["id"], "key": key, "title": title, "url": ev["url"]})
        dl_update(key, ver=(upd or {}).get("ver") or ev.get("ver") or None, ext_url=ev["url"], ext_host=host,
                  web=None, relink=None, direct={"name": f["name"], "url": f["url"], "headers": f.get("headers") or {}},
                  files=[{"name": f["name"], "size": 0}],
                  patch_for=game, patch_src=ev.get("src"))
        self.web_dls.pop(key, None)
        self.web_given = dict(getattr(self, "web_given", {}), **{key: (ev["key"], attr)})
        self.web_dl_told(title, game, "يتنزّل الآن — تابعه في «التنزيلات»، وسيُثبَّت تلقائياً.")
        self.dl_kick()
        self.ops_refresh()
    elif d == "img":
        dl_update(key, image=ev["url"])
        self.dl_page_refresh(True)
    elif d == "prog":
        spd = getattr(self, "_web_spd", {})
        self._web_spd = spd
        self.dl_prog[key] = (ev["a"], ev["b"], dl_speed_update(spd.setdefault(key, {}), ev["a"]))
    elif d == "done":
        self.web_dls.pop(key, None)
        self.dl_prog.pop(key, None)
        if (dl_load().get(key) or {}).get("patch_for"):
            self.dl_patch_ready(key, ev["path"])
        else:
            self.dl_import_ui(key, ev["path"])
    elif d == "fail":
        self.web_dls.pop(key, None)
        self.dl_prog.pop(key, None)
        if (dl_load().get(key) or {}).get("status") != "cancelled":
            dl_update(key, status="error", err="انقطع التنزيل — افتح الصفحة ونزّله من جديد")
        self.ops_refresh()


def web_dl_told(self, title, game, text):
    """إشعار بدء التنزيل. game: لعبة الباتش («?» = ليست معروفة)، وتقدّمه في بطاقة باتشاتها."""
    known = game and game != "?"
    if known and self.pages.currentIndex() == 4 and self.game_path == game:
        return  # بطاقته أمامه وفيها التقدّم: الإشعار يغطيها
    act = (("افتح بطاقته", lambda: self.open_game(game)),) if known else (("عرض التنزيلات", lambda: self.open_downloads()),)
    self.toast("⬇ " + title, "يتنزّل الباتش في بطاقة «الباتشات والمودات»، ثم تُفتح نافذة تركيبه." if known else
               "يتنزّل الباتش، ثم تُفتح نافذة تركيبه." if game else text, actions=act)


def web_dl_take(self, key):
    """رفض الموقع محرك البرنامج من أول الملف (ملفه مربوط بجلسة المتصفح): النافذة التي سلّمته تنزّله بنفسها. يعيد False إن أُغلقت."""
    wkey, attr = getattr(self, "web_given", {}).get(key) or (None, None)
    pr = getattr(self, attr, None) if attr else None
    url = ((dl_load().get(key) or {}).get("direct") or {}).get("url")
    if not url or not self.web_alive(pr):
        return False
    self.web_send(pr, cmd="take", key=wkey, url=dl_url_clean(url))

    def check():  # لم يبدأ: يُطلب من اللاعب كما لو انتهى الرابط
        if (dl_load().get(key) or {}).get("status") == "browser":
            self.dl_relink_told(key)
    QtCore.QTimer.singleShot(15000, check)
    return True


def f95_game_title(self, thread):
    return f95_title_parse((thread or {}).get("title") or "", (thread or {}).get("id", ""))
