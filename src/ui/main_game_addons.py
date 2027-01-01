# @arabizer-part indent=8
# ================= بطاقات أسفل صفحة اللعبة: «إضافات اللعبة (DLC)» =================
# لا تظهر البطاقة إلا وفيها شيء. ما على الجهاز والقائمة المحفوظة أولاً، ثم أسعار اليوم في الخلفية: فتح الصفحة لا ينتظرها.
ADDONS_FIRST = 5  # صفوف كل مجموعة قبل «عرض الكل»: لبعض الألعاب عشرات الإضافات
ADDONS_EXTRA = {"music": "موسيقى، لا تغيّر اللعبة", "art": "ملفات مرافقة، لا تغيّر اللعبة"}


def game_addons(self, p):
    """مكان البطاقتين، قطعة من قطع الصفحة توضع تحت «عن اللعبة» وبعرضها: الإضافات ثم الباتشات."""
    w = QtWidgets.QWidget()
    v = QtWidgets.QVBoxLayout(w)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(DS_SPACE[3])
    self.card_host(p, v, "addons_host", self.addons_card, self.addons_load)
    self.card_host(p, v, "patches_host", self.patches_card, self.patches_load)
    return w


def card_host(self, p, v, name, make, load):
    """مكان بطاقة يبقى مخفياً حتى يصل محتواها من load(host)."""
    host = QtWidgets.QWidget()
    hl = QtWidgets.QVBoxLayout(host)
    hl.setContentsMargins(0, 0, 0, 0)
    host.hide()
    host.data = host.root = None
    host.ready, host.make = True, make
    v.addWidget(host)
    old = getattr(self, name, None)
    setattr(self, name, host)
    if os.path.isdir(p):
        host.root = p
        if old is not None and old.root == p and old.data:  # الصفحة نفسها تُبنى من جديد: بطاقتها كما كانت، بلا قفزة
            self.addons_fill(host, old.data, False)
        load(host)


def addons_load(self, host):
    """يملأ البطاقة في الخلفية."""
    p, e = host.root, lib_get(host.root) or {}
    host.ready = False

    def put(data, last):
        def ui():
            try:
                self.addons_fill(host, data, last)
            except RuntimeError:  # أُغلقت الصفحة
                pass
        self.bridge.ui.emit(ui)

    def job():
        facts = store = None
        try:
            facts = game_dlc_facts(p, e)
            store = dlc_saved(facts["store"], facts["id"]) if facts else None
            if facts and dlc_old(store):
                put(dlc_card(facts, store), False)
                store = dlc_fetch(facts)
                dlc_save(facts["store"], facts["id"], store)
        except Exception as ex:  # noqa — بلا إنترنت: يبقى ما على الجهاز وآخر قائمة محفوظة
            _diag("addons %s: %r" % (os.path.basename(p), ex))
        data = dlc_card(facts, store) if facts else None
        if data and dlc_old(store):
            data["old"] = True
        put(data, True)
    threading.Thread(target=job, daemon=True).start()


def addons_fill(self, host, data, last):
    if data != host.data:
        old, was = host.layout().takeAt(0), None
        if old:
            gone = old.widget()
            cur = self.pad.cur if BIGMODE["on"] and getattr(self, "pad", None) else None
            if cur is not None and self.pad._alive(cur) and gone.isAncestorOf(cur):  # يد التحكم على زر فيها: يبقى عليه
                was = (self.card_row_key(cur, host), cur.text())
            gone.hide()
            gone.setParent(None)  # يخرج الآن لا حين يُحذف: بطاقتان معاً في الصفحة لحظة التحديث
            gone.deleteLater()
        host.data = data
        if data:
            host.layout().addWidget(host.make(host.root, data))
        host.setVisible(bool(data))
        if was:  # بعد أن تظهر البطاقة الجديدة: أزرارها قبل ذلك مخفية
            QtCore.QTimer.singleShot(0, host, lambda: self.card_focus(host, was))
    host.ready = last
    p, name, empty = getattr(self, "card_goto", None) or (None, None, None)
    if last and p == host.root and host is getattr(self, name or "", None):
        self.card_show(p, name, empty)


def addons_card(self, p, data):
    """بطاقة «إضافات اللعبة (DLC)»: ما عندك، ثم ما في المتجر بسعره، ثم ما ليس محتوى لعب."""
    w = QtWidgets.QFrame()
    w.setObjectName("bigCard")
    gl = QtWidgets.QVBoxLayout(w)
    gl.setContentsMargins(*[DS_SPACE[4]] * 4)
    gl.setSpacing(DS_SPACE[2])
    top = QtWidgets.QHBoxLayout()
    top.addWidget(ar_label("إضافات اللعبة (DLC)", "setGroup"), 1)
    if data["mine"] is not None and data["all"] and data["store"] != "epic":
        top.addWidget(ar_label("تملك %d من %d" % (data["mine"], data["all"]), "muted"))
    gl.addLayout(top)
    rows, by, store = data["rows"], data["by"], STORE_NAMES[data["store"]]
    notes = []
    if data["busy"]:
        notes.append("اللعبة في التنزيلات الآن، وتتغير إضافاتها بعد اكتمالها.")
    if data["store"] != "steam" and not by:
        notes.append("ادخل بحسابك من «%s» ليظهر ما تملكه منها." % settings_path(data["store"]))
    elif data["mine"] is None and data["store"] != "epic":
        notes.append("تعذر معرفة ما تملكه منها على هذا الجهاز.")
    if by == "app" and any(x["own"] for x in rows):
        notes.append("تطبيق Steam يثبّت إضافات هذه اللعبة ويزيلها، من خصائص اللعبة فيه.")
    if data["store"] == "epic":
        notes.append("هذه إضافاتك وحدها. متجر Epic Games لا يسمح للبرامج بقراءة أسعاره.")
    if data.get("old") and data["store"] != "epic":
        notes.append("تعذر الوصول إلى متجر %s الآن، فقد تكون الأسعار قديمة." % store if data["all"] else
                     "تعذر الوصول إلى متجر %s الآن، فهذه إضافاتك وحدها." % store)
    if notes:
        gl.addWidget(ar_label(" ".join(notes), "muted", True))
    play = [x for x in rows if x["kind"] == "play"]
    for title, some in (("عندك", [x for x in play if x["own"]]), ("في المتجر", [x for x in play if not x["own"]]),
                        ("ليست محتوى لعب", [x for x in rows if x["kind"] != "play"])):
        if not some:
            continue
        gl.addWidget(ar_label(title, "setDesc"))
        made = [self.addons_row(p, x, data["store"]) for x in some]
        gl.addWidget(self.set_card(made))
        if len(made) > self.ADDONS_FIRST + 1:
            for r in made[self.ADDONS_FIRST:]:
                r.hide()
            b = button("عرض الكل (%d)" % len(made), "link")
            b.clicked.connect(lambda *_, b=b, made=made: ([r.show() for r in made], b.hide()))
            gl.addWidget(b, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
    return w


def card_row(self, title, desc, control):
    """صف في البطاقتين: الاسم الطويل ينزل سطراً (واسم ملف بلا مسافات ينقطع عند رموزه)، فلا يوسّع الصفحة."""
    r = self.set_row(title, desc, control)
    t = r.findChild(QtWidgets.QLabel, "setTitle")
    t.setText(re.sub(r"\S{25,}", lambda m: re.sub(r"([_.-])(?=\w)", "\\1\u200b", m[0]), t.text()))
    t.setWordWrap(True)
    t.setContentsMargins(6, 0, 0, 0)  # Qt يزيح سطراً لاتينياً ملفوفاً بعرض مسافته الأخيرة: كان أول حرفه يُقصّ
    return r


def addons_row(self, p, x, store):
    """صف إضافة: اسمها وحالتها، ثم سعرها وزرها."""
    size = fmt_size(x["disk"]) if x["disk"] else ""
    bits, ctl = [], []
    if x["own"]:
        if x["on"]:
            bits.append("مثبتة" if x["disk"] or x["can"] else "مفعّلة، وملفاتها ضمن اللعبة")
        else:
            bits.append(("تملكها، ولا ملفات لها تُنزَّل" if store == "epic" else "تملكها") if x["on"] is None else "تملكها، وغير مثبتة")
        if size:
            bits.append("\u2068%s\u2069" % (size if x["on"] or not x["down"] else fmt_size(x["down"])))
        if x["can"]:
            ctl.append(button("إزالة", "dangerPill", lambda: self.addons_set(p, x, False)) if x["on"] else
                       button("تثبيت", "accentPill", lambda: self.addons_set(p, x, True)))
    else:
        cost = "مجانية" if x["free"] else "\u2066%s\u2069" % x["price"] if x["price"] else ""
        if x["off"] and x["was"]:
            chip = pill("خصم %d٪" % x["off"], "ok")
            chip.setFixedHeight(26)
            ctl.append(chip)
            was = ar_label("\u2066%s\u2069" % x["was"], "muted")
            f = was.font()
            f.setStrikeOut(True)
            was.setFont(f)
            both = QtWidgets.QWidget()  # السعر فوق السابق: متجاورين كانا يوسّعان الصفحة في نافذة ضيقة
            bv = QtWidgets.QVBoxLayout(both)
            bv.setContentsMargins(0, 0, 0, 0)
            bv.setSpacing(0)
            bv.addWidget(ar_label(cost, "setTitle"))
            bv.addWidget(was)
            ctl.append(both)
        elif cost:
            ctl.append(ar_label(cost, "setTitle"))
        if not cost:
            bits.append("لا سعر لها في المتجر الآن" if store == "steam" else "سعرها في صفحتها")
        ctl.append(button("فتح صفحتها في " + STORE_NAMES[store], "pillBtn", lambda: self.addons_page(p, x["url"])))
    if x["kind"] != "play":
        bits.append(self.ADDONS_EXTRA[x["kind"]])
    r = self.card_row("\u2068%s\u2069" % x["name"], " · ".join(bits), self.set_ctl(*ctl) if ctl else None)
    r.addon = r.key = x["id"]
    return r


def addons_page(self, p, url):
    """صفحة الإضافة الرسمية. قد يشتريها اللاعب منها، فتُقرأ القائمة من جديد حين يعود إلى صفحة اللعبة."""
    facts = game_dlc_facts(p, lib_get(p) or {})
    saved = dlc_saved(facts["store"], facts["id"]) if facts else None
    if saved:
        dlc_save(facts["store"], facts["id"], dict(saved, t=0))
    self.open_url(url)


def addons_show(self, p):
    """«إدارة الإضافات» من إعدادات اللعبة وقائمتها: صفحة اللعبة على بطاقة إضافاتها."""
    self.card_show(p, "addons_host", lambda: self.toast("لا إضافات لهذه اللعبة", "لم نجد لها إضافات عندك ولا في متجرها.", "info"))


def patches_show(self, p):
    """«الباتشات والمودات» من قائمة اللعبة: بطاقتها، أو اختيار ملف باتش إن لم يكن فيها شيء بعد."""
    self.card_show(p, "patches_host", lambda: self.install_patch_ui(p))


def card_show(self, p, name, empty):
    """صفحة اللعبة على بطاقة من بطاقتيها، وفي الشاشة الكبيرة يصير التحديد على أول زر فيها. empty() إن لم يكن فيها شيء."""
    host = getattr(self, name, None)
    if getattr(self, "game_path", None) != p or host is None or host.root != p:
        self.open_game(p)
        host = getattr(self, name)
    self.go(4)
    self.card_goto = None if host.ready else (p, name, empty)
    if not host.ready:  # addons_fill يعود إلى هنا حين تكتمل
        return
    if not host.data:
        empty()
        return

    def scroll():
        try:
            self.game_scroll.widget().layout().activate()
            self.game_scroll.verticalScrollBar().setValue(host.mapTo(self.game_scroll.widget(), QtCore.QPoint(0, 0)).y() - DS_SPACE[4])
            if BIGMODE["on"]:
                self.card_focus(host)
        except RuntimeError:
            pass
    QtCore.QTimer.singleShot(60, scroll)


def card_focus(self, host, was=None):
    """التحديد على زر في البطاقة: was (صفه، نصه) كما كان قبل أن تُملأ من جديد، أو الزر الذي صار مكانه في صفه، أو أول زر."""
    row, text = was or (None, None)
    bs = [b for b in host.findChildren(QtWidgets.QAbstractButton) if b.isVisibleTo(host) and b.isEnabled()]
    mine = [b for b in bs if row and self.card_row_key(b, host) == row]
    b = next((b for b in mine if b.text() == text), None) or next(iter(mine or bs), None)
    if b is not None:
        self.pad._set(b)


def card_row_key(self, w, host):
    """مفتاح الصف الذي فيه العنصر (رقم الإضافة أو الباتش أو ناشره)، أو اسم الزر نفسه إن كان خارج الصفوف."""
    b = w
    while w is not None and w is not host:
        if getattr(w, "key", None):
            return w.key
        w = w.parentWidget()
    return b.text()


def addons_set(self, p, x, on):
    """يثبّت إضافة تملكها أو يزيلها: عبر Steam المخفي، أو من ملفات المتجر. بقية الإضافات تبقى كما هي."""
    e, j = lib_get(p) or {}, dlc_job_for(p)
    if j:
        self.addons_set_files(p, j, x, on)
        return
    title, name = "إضافات اللعبة", "\u2068%s\u2069" % x["name"]
    if self.steam_busy_for(p, title):
        return
    if not on and QtWidgets.QMessageBox.question(
            self, title, "إزالة %s من جهازك؟ تبقى ملكك وتعيدها متى شئت.\n\nيُعاد تشغيل Steam في الخلفية." % name) \
            != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    appid = str(e.get("appid") or "")

    def work(pr, st):
        off = {y["id"] for y in (steam_dlc_state(appid) or {}).get("dlc") or [] if not y["on"]}
        steamwin_dlc_set(p, appid, sorted(off - {x["id"]} if on else off | {x["id"]}), pr, st)

    def then():
        self.toast("ثُبّتت الإضافة" if on else "أُزيلت الإضافة", name)
        if (e.get("done") or e.get("updated")) and not e.get("restored"):  # نصوصها الجديدة، وما حدّثه Steam معها
            self.game_updates_bg({p}, settled=True)
        if self.game_path == p:
            self.addons_load(self.addons_host)
    self.install_runtime_ui(work, title, "⏳ أجهّز Steam…", then, title=title)


def addons_set_files(self, p, j, x, on):
    """إضافة لعبة ينزّل البرنامج ملفاتها: التغيير تنزيل كغيره، فيه تقدّمه وإيقافه، ولا تُمس اللعبة حتى يكتمل."""
    title, name = "إضافات اللعبة", "\u2068%s\u2069" % x["name"]
    why = self.store_game_busy(j["dest"])
    if why:
        QtWidgets.QMessageBox.information(self, title, why)
        return
    text = ("تثبيت %s؟" if on else "إزالة %s من جهازك؟ تبقى ملكك وتعيدها متى شئت.") % name
    more = []
    if j.get("update_ver"):
        more.append("وللعبة نسخة أحدث، فتُحدَّث معها.")
    if j["store"] == "epic" and not on:
        more.append("إن كانت قد استبدلت ملفات من اللعبة فيفحص البرنامج ملفاتها كلها ويعيد الأصلية.")
    if not j.get(j["store"] + "_files"):  # ثبّتها مثبّت المتجر: أول مرة تُقارن كل ملفاتها
        more.append("يقارن البرنامج ملفات اللعبة كلها أولاً. إعداداتك التي تحفظها اللعبة داخل مجلدها قد ترجع لأصلها.")
    if (not on or more) and QtWidgets.QMessageBox.question(self, title, "\n\n".join([text] + more)) \
            != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    was = j.get("dlc_off") or []
    off = {y["id"] for y in files_dlc_local(j, dlc_saved(j["store"], j["id"])) if not y["on"]} | set(was)
    dl_update(j["key"], dlc_off=sorted(off - {x["id"]} if on else off | {x["id"]}), dlc_was=was,
              verify=None if j.get(j["store"] + "_files") else True)
    self.dl_resume(j["key"])
    self.toast(("تثبيت " if on else "إزالة ") + name, "لا تفتح اللعبة حتى يكتمل.",
               actions=(("عرض التنزيلات", lambda: self.open_downloads()),))
    self.open_game(p)
