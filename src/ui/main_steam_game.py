# @arabizer-part indent=8
# ================= ستيم في صفحة اللعبة: الإضافات والإنجازات =================
DLC_MORE = ("إضافة أخرى", "إضافتان", "إضافات", "إضافة")


def dlc_rows(self, rows, checks, changed):
    """قائمة إضافات بمربعاتها (نافذة التثبيت، وإدارة الإضافات بعده). checks تُملأ: {الرقم: مربعه} لما له ملفات."""
    host = QtWidgets.QWidget()
    hl = QtWidgets.QVBoxLayout(host)
    hl.setContentsMargins(0, 0, 0, 0)
    hl.setSpacing(12)
    for x in rows:
        r = QtWidgets.QHBoxLayout()
        r.setSpacing(12)
        c = QtWidgets.QCheckBox()
        switch_only(c)
        c.setChecked(x.get("on", True) or not x["disk"])
        c.setAccessibleName(x["name"])
        c.setEnabled(bool(x["disk"]))  # بلا ملفات: تفتحها اللعبة وحدها، فلا شيء يُستبعد
        if x["disk"]:
            c.toggled.connect(changed)
            checks[x["id"]] = c
        r.addWidget(c)
        n = ElideLabel(x["name"], "acctName")
        n.setTextFormat(Qt.TextFormat.PlainText)
        n.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
        r.addWidget(n, 1)
        r.addWidget(ar_label(fmt_size(x["down"]) if x["disk"] else "ضمن اللعبة، بلا تنزيل", "acctSub"))
        hl.addLayout(r)
    if len(rows) <= 5:
        return host
    sc = QtWidgets.QScrollArea()
    sc.setWidgetResizable(True)
    sc.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    sc.setWidget(host)
    sc.setFixedHeight(190)
    return sc


def dlc_ui(self, p):
    """«إدارة الإضافات» للعبة مثبتة: ما تملكه منها، وتختار ما يبقى على جهازك."""
    e = lib_get(p) or {}
    name, appid = e.get("name") or game_name(p), str(e.get("appid") or "")
    d = self.dlc_dlg = QtWidgets.QDialog(self)
    d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    d.setWindowTitle("إضافات اللعبة")
    d.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    d.setFixedWidth(520)
    v = QtWidgets.QVBoxLayout(d)
    v.setContentsMargins(28, 24, 28, 24)
    v.setSpacing(DS_SPACE[4])
    t = ar_label(name, "cardTitle", True)
    t.setTextFormat(Qt.TextFormat.PlainText)
    v.addWidget(t)
    d.note = ar_label("جارٍ قراءة إضافاتها من Steam…", "muted", True)
    v.addWidget(d.note)
    d.box = QtWidgets.QVBoxLayout()
    v.addLayout(d.box)
    d.sum = ar_label("", "muted", True)
    v.addWidget(d.sum)
    row = QtWidgets.QHBoxLayout()
    row.setSpacing(DS_SPACE[2])
    row.addStretch(1)
    row.addWidget(button("إغلاق", "pillBtn", d.reject))
    d.ok = button("طبّق", "accentPill", lambda: accept())
    d.ok.setMinimumWidth(120)
    row.addWidget(d.ok)
    v.addLayout(row)
    d.checks, d.rows = {}, {}

    def sync(*_):
        add = [x for k, x in d.rows.items() if d.checks[k].isChecked() and not x["on"]]
        rem = [x for k, x in d.rows.items() if x["on"] and not d.checks[k].isChecked()]
        d.ok.setVisible(bool(d.rows))
        d.ok.setEnabled(bool(add or rem))
        d.sum.setText("\u200f" + "، ".join(s_ for s_ in (
            "ينزل %s" % fmt_size(sum(x["down"] for x in add)) if add else "",
            "يُحذف %s" % fmt_size(sum(x["disk"] for x in rem)) if rem else "") if s_))
        d.sum.setVisible(bool(add or rem))
        v.activate()
        d.setFixedHeight(max(v.totalHeightForWidth(d.width()), v.totalMinimumSize().height()))

    def fill(data):
        rows, more = (data or {}).get("dlc") or [], (data or {}).get("more") or 0
        d.rows = {x["id"]: x for x in rows if x["disk"]}
        text = ("لم يحفظ Steam بيانات هذه اللعبة بعد. شغّلها مرة ثم افتح هذه النافذة." if data is None else
                "اختر ما يبقى على جهازك. ما تزيله يبقى ملكك وتعيده متى شئت." if d.rows else
                "إضافاتك تأتي مع اللعبة نفسها، فلا شيء يُنزَّل أو يُحذف." if rows else "لا تملك إضافات لهذه اللعبة.")
        if more:
            text += " ولها %s لا تملكها." % ar_n(more, *self.DLC_MORE)
        d.note.setText("\u200f" + text)
        if rows:
            host = self.dlc_rows(rows, d.checks, sync)
            d.box.addWidget(host)
            host.show()  # التخطيط يُظهره لاحقاً، والارتفاع يُحسب الآن
        sync()

    def accept():
        off = [k for k, c in d.checks.items() if not c.isChecked()]
        if self.steam_busy_for(p, "إضافات اللعبة"):
            return
        d.accept()

        def then():
            self.toast("✔ إضافات «%s»" % name, "طُبّق اختيارك.")
            if (e.get("done") or e.get("updated")) and not e.get("restored"):  # إن حدّث ستيم اللعبة معها
                self.game_updates_bg({p}, settled=True)
        self.install_runtime_ui(lambda pr, st: steamwin_dlc_set(p, appid, off, pr, st), "إضافات اللعبة",
                                "⏳ أجهّز Steam…", then, title="إضافات اللعبة")

    def job():
        data = None
        try:
            data = steam_dlc_state(appid)
        except Exception as ex:  # noqa
            _diag("steam dlc: %r" % ex)

        def done():
            try:
                fill(data)
            except RuntimeError:  # أُغلقت النافذة
                pass
        self.bridge.ui.emit(done)
    sync()
    threading.Thread(target=job, daemon=True).start()
    d.setWindowModality(Qt.WindowModality.WindowModal)
    d.show()
    return d


def cloud_conflict_ui(self, p, then):
    """حفظ لعبة ستيم تغيّر على هذا الجهاز وعلى جهاز آخر: يختار اللاعب أيهما يبقى، ثم then() (التشغيل من جديد)."""
    e = lib_get(p) or {}
    appid = str(e.get("appid") or "")
    files = steam_cloud_conflicts(appid)

    def choose(keep):
        got = []

        def ok():
            self.toast("نُسخ حفظ هذا الجهاز احتياطياً", "إن احتجته: افتح المجلد.", tone="info",
                       actions=[("افتح المجلد", lambda: self.open_folder(got[0]))])
            then()
        self.install_runtime_ui(lambda _pr, _st: got.append(steam_cloud_resolve(appid, p, keep)), "الحفظ السحابي",
                                "⏳ أنسخ حفظك احتياطياً…", ok, title="الحفظ السحابي")
    return self.save_pick_dialog(
        e.get("name") or game_name(p), max([x[1] for x in files] or [0]), max([x[2] for x in files] or [0]), choose,
        "ينسخ البرنامج حفظ هذا الجهاز احتياطياً قبل أي تغيير. أما حفظ السحابة فلا يُسترجع إن استبدلته.")


def save_pick_dialog(self, name, here, cloud, pick, foot, other=None):
    """نافذة «أي حفظ يبقى؟» لكل المنصات. here وcloud: وقت كل حفظ. pick("here" أو "cloud"): ما اختاره اللاعب.
    other: زر ثالث (نصه، فعله، شرحه)."""
    d = self.cloud_dlg = QtWidgets.QDialog(self)
    d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    d.setWindowTitle("أي حفظ يبقى؟")
    d.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    d.setFixedWidth(560)
    v = QtWidgets.QVBoxLayout(d)
    v.setContentsMargins(28, 24, 28, 24)
    v.setSpacing(DS_SPACE[4])
    v.addWidget(ar_label("أي حفظ يبقى؟", "cardTitle", True))
    v.addWidget(ar_label("تغيّر حفظ \u2068%s\u2069 على هذا الجهاز وعلى جهاز آخر، ولا يمكن الجمع بينهما." % name, "muted", True))
    d.pick = {}

    def choose(keep):
        d.accept()
        pick(keep)
    for keep, title, t, note in (
            ("here", "حفظ هذا الجهاز", here, "يُرفع إلى السحابة ويستبدل ما فيها"),
            ("cloud", "حفظ السحابة", cloud, "ينزل إلى هذا الجهاز ويستبدل ما فيه")):
        c = QtWidgets.QFrame()
        c.setObjectName("bigCard")
        h = QtWidgets.QHBoxLayout(c)
        h.setContentsMargins(16, 14, 16, 14)
        h.setSpacing(DS_SPACE[3])
        tv = QtWidgets.QVBoxLayout()
        tv.setSpacing(4)
        newest = " (الأحدث)" if t and t == max(here, cloud) and here != cloud else ""
        tv.addWidget(ar_label(title + newest, "acctName"))
        tv.addWidget(ar_label("%s، %s" % (fmt_ago(t), time.strftime("\u2068%Y-%m-%d %H:%M\u2069", time.localtime(t)))
                              if t else "وقته غير معروف", "acctSub", True))
        tv.addWidget(ar_label(note, "acctSub", True))
        h.addLayout(tv, 1)
        b = d.pick[keep] = button("أبقِ هذا", "pillBtn", lambda keep=keep: choose(keep))
        b.setAccessibleName("أبقِ " + title)
        b.setAutoDefault(False)  # الاختيار يستبدل حفظاً: لا يقع بضغطة Enter
        h.addWidget(b, 0, Qt.AlignmentFlag.AlignVCenter)
        v.addWidget(c)
    v.addWidget(ar_label(foot, "muted", True))
    row = QtWidgets.QHBoxLayout()
    if other:
        o = d.pick["other"] = button(other[0], "pillBtn", lambda: (d.accept(), other[1]()), other[2])
        o.setAutoDefault(False)
        row.addWidget(o)
    row.addStretch(1)
    later = button("لاحقاً", "pillBtn", d.reject, "لا يتغير شيء، ولا تبدأ اللعبة")
    later.setDefault(True)
    row.addWidget(later)
    v.addLayout(row)
    v.activate()
    d.setFixedHeight(max(v.totalHeightForWidth(d.width()), v.totalMinimumSize().height()))
    d.setWindowModality(Qt.WindowModality.WindowModal)
    d.show()
    later.setFocus()
    return d


ACH_PAGE = 5  # كم أيقونة إنجاز في صفحة اللعبة


def ach_of(self, e):
    """(اسم المنصة، مفتاح الترجمة المحفوظة، الإنجازات) من ستيم أو GOG. القائمة فارغة إن لم تُعرف للعبة إنجازات."""
    if e.get("appid") and e.get("steamcmd") and steamwin_installed():
        return "Steam", e["appid"], steam_achievements(e["appid"])
    d = self.store_play(e.get("path") or "")
    return "GOG", "gog-%s" % d.get("gid"), d.get("ach") or []


def ach_block(self, e):
    """بطاقة الإنجازات: كم فُتح منها، وآخر ما فُتح، وزر القائمة. None إن لم تُعرف للعبة إنجازات."""
    items = self.ach_of(e)[2]
    if not items:
        return None
    n = sum(1 for a in items if a["done"])
    v = QtWidgets.QVBoxLayout()
    v.setSpacing(DS_SPACE[2])
    h = QtWidgets.QHBoxLayout()
    h.addWidget(ar_label("%d من %d" % (n, len(items)), "gpState"), 1)
    allb = button("كل الإنجازات", "goldLink", lambda: self.ach_dialog(e))
    allb.setAccessibleName("achAllBtn")
    h.addWidget(allb)
    v.addLayout(h)
    bar = ProgressLine(2)
    bar.setRange(0, len(items))
    bar.setValue(n)
    v.addWidget(bar)
    row = QtWidgets.QHBoxLayout()
    row.setSpacing(DS_SPACE[2])
    for a in items[:self.ACH_PAGE]:
        ic = self.ach_icon(a, 40)
        ic.setToolTip(a["name"])
        row.addWidget(ic)
    row.addStretch(1)
    v.addLayout(row)
    return v


def ach_icon(self, a, size):
    lb = QtWidgets.QLabel()
    lb.setFixedSize(size, size)
    lb.setAlignment(Qt.AlignmentFlag.AlignCenter)
    self.ach_icon_fill(lb, a, size)
    return lb


def ach_icon_fill(self, lb, a, size):
    dpr = self.devicePixelRatioF()
    pm = QtGui.QPixmap(a["icon"]) if a["icon"] and os.path.isfile(a["icon"]) else QtGui.QPixmap()
    if pm.isNull():  # لم تنزل أيقونته بعد
        pm = make_icon("target", colors["muted"], 22).pixmap(22, 22)
    else:
        pm = pm.scaled(int(size * dpr), int(size * dpr), Qt.AspectRatioMode.KeepAspectRatio,
                       Qt.TransformationMode.SmoothTransformation)
        pm.setDevicePixelRatio(dpr)
    lb.setPixmap(pm)


def ach_icons_get(self, todo, size):
    """ينزّل في الخلفية أيقونات القائمة التي لم تنزل بعد. todo: [(الإنجاز، مكان أيقونته)]."""
    def show(a, lb):
        try:
            self.ach_icon_fill(lb, a, size)
        except RuntimeError:  # أُغلقت النافذة
            pass

    def one(x):
        if fetch_media_file(x[0]["url"]):
            self.bridge.ui.emit(lambda: show(*x))

    def job():
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(4) as ex:
            list(ex.map(one, todo))
    threading.Thread(target=job, daemon=True).start()


def ach_dialog(self, e):
    """كل الإنجازات: المفتوحة أولاً. الأسماء والأوصاف بالعربية بخدمة الترجمة المختارة (تُحفظ فلا تُترجم مرتين)."""
    _nm, key, items = self.ach_of(e)
    d = self.steam_dlg = QtWidgets.QDialog(self)
    d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    d.setWindowTitle("إنجازات %s" % (e.get("name") or ""))
    d.resize(520, 620)
    v = QtWidgets.QVBoxLayout(d)
    v.setContentsMargins(20, 20, 20, 20)
    v.setSpacing(DS_SPACE[3])
    rows = []

    def pick(k):
        for a, f, _n, _d in rows:
            f.setVisible(k == "all" or a["done"] == (k == "done"))
    n = sum(1 for a in items if a["done"])
    seg = segment([("all", "الكل %d" % len(items)), ("done", "مفتوحة %d" % n), ("left", "باقية %d" % (len(items) - n))], pick)
    seg.btns["all"].setChecked(True)
    v.addWidget(seg, 0, Qt.AlignmentFlag.AlignLeft)
    sa = QtWidgets.QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    box = QtWidgets.QWidget()
    box.setObjectName("scrollBody")
    bv = QtWidgets.QVBoxLayout(box)
    bv.setContentsMargins(0, 0, 0, 0)
    bv.setSpacing(DS_SPACE[1])
    right = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute
    late = []
    for a in items:
        f = QtWidgets.QFrame()
        h = QtWidgets.QHBoxLayout(f)
        h.setContentsMargins(0, DS_SPACE[2], 0, DS_SPACE[2])
        h.setSpacing(DS_SPACE[3])
        ic = self.ach_icon(a, 48)
        h.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
        if a.get("url") and not os.path.isfile(a["icon"]):
            late.append((a, ic))
        tv = QtWidgets.QVBoxLayout()
        tv.setSpacing(2)
        nm = label("", "acctName", True)
        ds = label("", "acctSub", True)
        for w in (nm, ds):
            w.setTextFormat(Qt.TextFormat.PlainText)
            w.setAlignment(right)
            tv.addWidget(w)
        h.addLayout(tv, 1)
        if a["t"]:
            h.addWidget(label(time.strftime("%Y-%m-%d", time.localtime(a["t"])), "acctSub"), 0, Qt.AlignmentFlag.AlignTop)
        bv.addWidget(f)
        rows.append((a, f, nm, ds))
    bv.addStretch(1)

    def fill(ar):
        for a, _f, nm, ds in rows:
            nm.setText("\u200f" + ar.get(a["name"], a["name"]))
            secret = a["hidden"] and not a["done"]
            ds.setText("\u200f" + ("إنجاز مخفي: يظهر وصفه حين تفتحه" if secret else ar.get(a["desc"], a["desc"])))
            ds.setVisible(bool(secret or a["desc"]))
    texts = [t for a in items for t in (a["name"], a["desc"]) if t and not has_arabic(t)]
    saved = ach_ar_load(key)
    fill(saved)
    todo = [t for t in dict.fromkeys(texts) if t not in saved]
    if todo and cfg.get("desc_ar", True) is not False:
        def job():
            try:
                res, _ = make_live_translator(cfg, None).translate(todo)
            except Exception:  # noqa — تبقى بلغتها، وتُترجم حين تُفتح القائمة مرة أخرى
                return
            ar = ach_ar_save(key, dict(saved, **{k: x for k, x in res.items() if x}))

            def show():
                try:
                    fill(ar)
                except RuntimeError:  # أُغلقت النافذة قبل أن تصل الترجمة
                    pass
            self.bridge.ui.emit(show)
        threading.Thread(target=job, daemon=True).start()
    sa.setWidget(box)
    v.addWidget(sa, 1)
    if late:
        self.ach_icons_get(late, 48)
    d.show()
