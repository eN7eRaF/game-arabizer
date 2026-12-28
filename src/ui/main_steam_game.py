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
        c.setProperty("bare", "true")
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
    d.note = ar_label("جارٍ قراءة إضافاتها من ستيم…", "muted", True)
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
        text = ("لم يحفظ ستيم بيانات هذه اللعبة بعد. شغّلها مرة ثم افتح هذه النافذة." if data is None else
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
                                "⏳ أجهّز ستيم…", then, title="إضافات اللعبة")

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


def ach_block(self, e):
    """بطاقة الإنجازات: كم فُتح منها، وآخر ما فُتح، وزر القائمة. None إن لم تكن للعبة إنجازات محفوظة عند ستيم."""
    if not (e.get("appid") and e.get("steamcmd") and steamwin_installed()):
        return None
    items = steam_achievements(e["appid"])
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
    for a in items[:5]:
        ic = self.ach_icon(a, 40)
        ic.setToolTip(a["name"])
        row.addWidget(ic)
    row.addStretch(1)
    v.addLayout(row)
    return v


def ach_icon(self, a, size):
    lb = QtWidgets.QLabel()
    lb.setFixedSize(size, size)
    dpr = self.devicePixelRatioF()
    pm = QtGui.QPixmap(a["icon"]) if a["icon"] and os.path.isfile(a["icon"]) else QtGui.QPixmap()
    if pm.isNull():  # ستيم لم ينزّل أيقونته بعد
        pm = make_icon("target", colors["muted"], 22).pixmap(22, 22)
    else:
        pm = pm.scaled(int(size * dpr), int(size * dpr), Qt.AspectRatioMode.KeepAspectRatio,
                       Qt.TransformationMode.SmoothTransformation)
        pm.setDevicePixelRatio(dpr)
    lb.setPixmap(pm)
    lb.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return lb


def ach_dialog(self, e):
    """كل الإنجازات: المفتوحة أولاً. الأسماء والأوصاف بالعربية بخدمة الترجمة المختارة (تُحفظ فلا تُترجم مرتين)."""
    items = steam_achievements(e["appid"])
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
    for a in items:
        f = QtWidgets.QFrame()
        h = QtWidgets.QHBoxLayout(f)
        h.setContentsMargins(0, DS_SPACE[2], 0, DS_SPACE[2])
        h.setSpacing(DS_SPACE[3])
        h.addWidget(self.ach_icon(a, 48), 0, Qt.AlignmentFlag.AlignTop)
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
    saved = ach_ar_load(e["appid"])
    fill(saved)
    todo = [t for t in dict.fromkeys(texts) if t not in saved]
    if todo and cfg.get("desc_ar", True) is not False:
        def job():
            try:
                res, _ = make_live_translator(cfg, None).translate(todo)
            except Exception:  # noqa — تبقى بلغتها، وتُترجم حين تُفتح القائمة مرة أخرى
                return
            ar = ach_ar_save(e["appid"], dict(saved, **{k: x for k, x in res.items() if x}))

            def show():
                try:
                    fill(ar)
                except RuntimeError:  # أُغلقت النافذة قبل أن تصل الترجمة
                    pass
            self.bridge.ui.emit(show)
        threading.Thread(target=job, daemon=True).start()
    sa.setWidget(box)
    v.addWidget(sa, 1)
    d.show()
