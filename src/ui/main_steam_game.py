# @arabizer-part indent=8
# ================= ستيم في صفحة اللعبة: الإنجازات =================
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
