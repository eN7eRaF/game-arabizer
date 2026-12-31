# @arabizer-part indent=8
# ================= الدخول إلى GOG وEpic Games وitch.io وAmazon Games: صفحة المنصة بإطارنا، ثم نافذة صغيرة بالحالة =================
LOGIN_SIZE = {"gog": [620, 780], "epic": [620, 800], "itch": [620, 800], "amazon": [620, 800]}  # صفحاتها عمود واحد
LOGIN_SITES = {"gog": ["gog.com"], "epic": ["epicgames.com"], "itch": ["itch.io"], "amazon": ["amazon.com"]}  # مواقع يُنسى دخولها حين يبدّل اللاعب حسابه


def web_login_page(self, kind, on_result, on_end, on_ready=None, why="", fresh=False, url=None):
    """صفحة الدخول الرسمية في عملية مستقلة. on_result(النتيجة)، أو on_end إن أُغلقت قبله: False أغلقها اللاعب، True انهارت،
    "net" لم تُفتح الصفحة (بلا اتصال). fresh: الدخول بحساب آخر، فلا يدخل الموقع بالحساب الذي يتذكره.
    يعيد حالتها: ["pr"] العملية الجارية. انهيار أول مرة يعيد فتحها بوضع العملية الواحدة."""
    first, title = WEB_LOGIN[kind]
    st = {"pr": None, "safe": False, "got": False}
    icon = ('<svg xmlns="http://www.w3.org/2000/svg" width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="{c}" '
            'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">%s</svg>')
    logo = BRAND_SVG.get(BRAND_KIND.get(kind, ""))
    c = load_cfg()
    args = {"mode": "login", "kind": kind, "url": url or first, "title": title, "size": self.LOGIN_SIZE.get(kind, [980, 760]),
            "net_end": kind in STORE_LOGINS, "fresh": self.LOGIN_SITES.get(kind) if fresh else None,
            "head": {"name": STORE_NAMES[kind], "why": why, "theme": c.get("theme", "dark"), "accent": c.get("accent"),
                     "logo": '<svg xmlns="http://www.w3.org/2000/svg" width="{s}" height="{s}" viewBox="0 0 24 24">'
                             '<path fill="{c}" d="%s"/></svg>' % logo if logo else icon % ICON_SVG["globe"],
                     "icons": {k: icon % ICON_SVG[k] for k in ("lock", "refresh", "back")}}}

    def on_event(ev):
        if ev.get("ready") and on_ready:
            on_ready()
        r = ev.get("result")
        if r and r.get("net"):
            st["got"] = True
            on_end("net")
        elif r and not r.get("cancel"):
            st["got"] = True
            on_result(r)

    def on_exit(crashed, _n):
        if st["got"]:
            return
        if crashed and not st["safe"]:
            st["safe"] = True
            st["pr"] = self.web_spawn(args, on_event, on_exit, safe=True)
            return
        on_end(crashed)
    st["pr"] = self.web_spawn(args, on_event, on_exit)
    return st


def web_page_close(self, st):
    """يغلق نافذة الدخول إن بقيت مفتوحة."""
    pr = (st or {}).get("pr")
    try:
        if pr is not None and pr.state() == QtCore.QProcess.ProcessState.Running:
            self.web_send(pr, cmd="quit")
            pr.kill()
    except RuntimeError:
        pass


def store_login(self, kind, then=None, swap=False):
    """الدخول إلى GOG أو Epic Games أو itch.io أو Amazon Games. then: ما يُكمل بعد نجاحه (مثل تنزيل توقف لأن الجلسة انتهت).
    swap: بحساب آخر، والحالي يبقى حتى ينجح الدخول."""
    old = getattr(self, "_store_login", None)
    if old and old["kind"] == kind and old["phase"] == "page":  # نافذتها مفتوحة خلف البرنامج: تظهر بدل ثانية
        self.web_send(old["page"]["pr"], cmd="raise")
        return
    if old:
        old["close"]()
    inside = self.web_ready(kind != "itch")  # itch.io يدخل من متصفح الجهاز أيضاً: لا يُطلب تثبيت المدمج لأجله
    if not inside and kind != "itch":
        return
    nm = STORE_NAMES[kind]
    d, v = self.ds_dialog("الدخول إلى " + nm, 440)
    d.setObjectName("storeLogin")
    d.setWindowModality(Qt.WindowModality.WindowModal)
    s = self._store_login = {"kind": kind, "phase": "", "page": None, "dlg": d}
    head = QtWidgets.QHBoxLayout()
    head.setSpacing(DS_SPACE[2])
    logo = QtWidgets.QLabel()
    logo.setPixmap(brand_icon(kind, colors["text"], 28).pixmap(28, 28))
    head.addWidget(logo)
    head.addWidget(ar_label("الدخول إلى " + nm, "setH1"), 1)
    v.addLayout(head)
    box = QtWidgets.QFrame()
    box.setObjectName("loginState")
    bh = QtWidgets.QHBoxLayout(box)
    bh.setContentsMargins(DS_SPACE[3], DS_SPACE[4], DS_SPACE[3], DS_SPACE[4])
    bh.setSpacing(DS_SPACE[2])
    ic = QtWidgets.QLabel()
    ic.setObjectName("loginIcon")
    ic.setFixedSize(40, 40)
    ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
    bh.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
    bv = QtWidgets.QVBoxLayout()
    bv.setSpacing(DS_SPACE[0])
    t1, t2 = ar_label("", "setTitle", True), ar_label("", "setDesc", True)
    t1.setAccessibleName("حالة الدخول")
    bar = QtWidgets.QProgressBar()
    bar.setObjectName("loginBar")
    bar.setTextVisible(False)
    bar.setFixedHeight(4)
    for x in (t1, t2):
        x.setTextFormat(Qt.TextFormat.PlainText)
        bv.addWidget(x)
    bv.addSpacing(DS_SPACE[1])
    bv.addWidget(bar)
    bv.addStretch(1)
    bh.addLayout(bv, 1)
    v.addWidget(box)
    foot = QtWidgets.QHBoxLayout()
    foot.setSpacing(DS_SPACE[2])
    foot.addStretch(1)
    quiet, gold = button("", "pillBtn"), button("", "accent")
    foot.addWidget(quiet)
    foot.addWidget(gold)
    v.addLayout(foot)
    acts = {}
    quiet.clicked.connect(lambda *_: acts["quiet"]())
    gold.clicked.connect(lambda *_: acts["gold"]())

    def show(phase, icon, tone, title, sub, no, yes=None, busy=False):
        """حالة واحدة: أيقونة وعنوان وشرح وزران. no وyes: (نص الزر، ما يفعله)."""
        s["phase"] = phase
        ic.setPixmap(make_icon(icon, colors[tone], 40).pixmap(20, 20))
        t1.setText("\u200f" + title)
        t2.setText("\u200f" + sub)
        bar.setVisible(busy)
        bar.setRange(0, 0)
        for b, a, k in ((quiet, no, "quiet"), (gold, yes, "gold")):
            b.setVisible(bool(a))
            if a:
                b.setText(a[0])
                acts[k] = a[1]
        gold.setDefault(bool(yes))
        (gold if yes else quiet).setFocus()
        d.adjustSize()
        if not d.isVisible():
            d.show()

    def close():
        s["closed"] = True
        self.web_page_close(s["page"])
        s.get("auth") and s["auth"].close()
        if getattr(self, "_store_login", None) is s:
            self._store_login = None
        d.hide()
        d.deleteLater()
    s["close"] = close
    d.rejected.connect(lambda: s.get("closed") or close())

    def page(web=inside):
        info = (self.acct_info.get(kind) or ("",))[0] if store_account(kind) else ""
        why = "ادخل بحسابك الآخر. يبقى الحالي متصلاً حتى تنهي الدخول." if swap else "انتهت جلسة %s. ألعابك المثبتة وتعريبها كما هي." % nm if info == "bad" or then else ""
        url = None
        if kind == "itch":
            s.get("auth") and s["auth"].close()
            try:
                au = s["auth"] = ItchAuth(lambda code, err: self.bridge.ui.emit(lambda: back(au, code, err)))
            except OSError as ex:
                fail(ex)
                return
            url = au.url
            if not web:
                self.open_url(url)
                show("browser", "globe", "text", "أكمل الدخول في متصفحك", "فتحنا صفحة itch.io فيه. وافق هناك، ويكتمل الدخول هنا وحده."
                     + (" إن ظهر حسابك الحالي فاخرج منه في الموقع أولاً." if swap else ""),
                     ("إلغاء", close), ("افتح الصفحة من جديد", lambda: self.open_url(url)), busy=True)
                return
        elif kind == "amazon":
            s["auth"] = AmazonAuth()
            url = s["auth"].url
        show("open", "globe", "text", "نفتح صفحة " + nm, "تكتب بياناتك في الصفحة نفسها، وتُغلق وحدها بعد الدخول.",
             ("إلغاء", close), busy=True)

        def ready():
            if not s.get("closed") and s["phase"] == "open":
                s["phase"] = "page"
                d.hide()  # نافذة واحدة أمام اللاعب: صفحة الدخول
        s["page"] = self.web_login_page(kind, lambda r: s.get("closed") or link(r), end, ready, why, swap, url)

    def back(au, code, err):
        """عاد اللاعب من صفحة موافقة itch.io."""
        if s.get("closed") or s.get("auth") is not au:
            return
        pg = s["page"]
        self.web_send((pg or {}).get("pr"), cmd="quit")  # تُغلق وحدها فيبقى دخول الموقع محفوظاً، وإلا تُنهى
        QtCore.QTimer.singleShot(3000, lambda: self.web_page_close(pg))
        if code:
            link({"code": code, "auth": au})
        elif err == "access_denied":  # رفض بنفسه: كإغلاق الصفحة
            close()
        else:
            fail(StoreError(err, http=400))

    def end(crashed):
        if s.get("closed") or s["phase"] not in ("open", "page"):  # أغلقناها نحن: عاد الرمز
            return
        if crashed == "net":
            fail(None)
            return
        if not crashed:  # أغلقها بنفسه
            close()
            return
        show("fail", "alert", "warn", "تعذر فتح صفحة الدخول", "نافذة المتصفح المدمج توقفت. ادخل من متصفحك، أو أرسل تقرير مشكلة.",
             ("إلغاء", close), ("ادخل من متصفحك", lambda: page(False) if kind == "itch" else (close(), self.store_link_dialog(kind, manual=True))))

    def link(res):
        show("link", "refresh", "accent", "تم الدخول، نجلب ألعابك", "قد يأخذ هذا دقيقة إن كانت كثيرة.",
             ("أكمل في الخلفية", d.hide), busy=True)

        def got(a, b):
            def ui():
                if not s.get("closed") and s["phase"] == "link" and a and not b:  # Amazon لا يقول كم الكل
                    t2.setText("\u200fوصل حتى الآن: %d." % a)
                elif not s.get("closed") and s["phase"] == "link" and b:
                    t2.setText("\u200fوصلنا %d من %d." % (a, b))
                    bar.setRange(0, b)
                    bar.setValue(a)
            self.bridge.ui.emit(ui)

        def job():
            acc = n = err = None
            try:
                acc = gog_login(res["url"]) if kind == "gog" else epic_login(res["text"]) if kind == "epic" else \
                    s["auth"].login(res["url"]) if kind == "amazon" else res["auth"].login(res["code"])
                try:
                    n = len(store_owned(kind, True, got))
                except Exception as ex:  # noqa — دخل فعلاً: القائمة وحدها تأخرت
                    _diag("%s list after login: %r" % (kind, ex))
            except Exception as ex:  # noqa
                err = ex
                _diag("%s login: %r %s" % (kind, ex, getattr(ex, "code", "")))

            def ui():
                if not s.get("closed"):
                    fail(err) if err is not None else done(acc, n)
            self.bridge.ui.emit(ui)
        threading.Thread(target=job, daemon=True).start()

    def done(acc, n):
        hidden = not d.isVisible()  # اختار «أكمل في الخلفية»: إشعار بدل نافذة تقاطعه
        title = "اتصل حساب " + (acc.get("name") or nm)
        sub = "لم تصل قائمة ألعابك الآن. اضغط «تحديث القوائم» في المكتبة بعد قليل." if n is None else \
            ar_n(n, "لعبة واحدة", "لعبتان", "ألعاب", "لعبة") + " في حسابك."
        self.acct_info[kind] = ("ok", acc.get("name"))
        self.accounts_after_link()
        if hidden or then:
            close()
            self.toast(title, sub)
            if then:
                then()
            return
        show("done", "check", "ok", title, sub, None, ("اعرض ألعابه", lambda: (close(), self.stores_open(kind))))
        QtCore.QTimer.singleShot(8000, lambda: s.get("closed") or close())

    def fail(err):
        http, step = getattr(err, "http", 0), epic_step_url(err) if kind == "epic" else None
        no, again = ("إلغاء", close), ("حاول من جديد", page)
        if step:
            sub = "مثل الموافقة على شروط جديدة أو تأكيد البريد. أكملها في الموقع، ثم ارجع هنا لتكمل الدخول."

            def go():
                self.open_url(step)
                show("step", "alert", "warn", "Epic Games يطلب خطوة في حسابك", sub, no, ("أكملتها، تابع", page))
            show("step", "alert", "warn", "Epic Games يطلب خطوة في حسابك", sub, no, ("أكملها في الموقع", go))
        elif http in (400, 401):
            show("fail", "alert", "warn", "لم يقبل %s الدخول" % nm, "رمز الدخول مؤقت، ويبطل إن تأخر وصوله. حاول من جديد.", no, again)
        elif http:
            show("fail", "alert", "warn", "%s لا يستجيب الآن" % nm, "ردّ الموقع بخطأ %d. حاول بعد قليل." % http, no, again)
        else:
            show("fail", "alert", "warn", "لم نصل إلى " + nm, "انقطع الاتصال أثناء الدخول. لم يتغير شيء في حساباتك، وتستطيع المحاولة من جديد.",
                 no, again)
    page()


def store_secrets_bg(self):
    """ينقل رموز الدخول القديمة إلى سلسلة المفاتيح بعد أن يثبت أن هذا الإصدار سليم (لا رجوع بعده)."""
    if _GUARD["healthy"]:
        threading.Thread(target=store_secrets_move, daemon=True).start()
