# @arabizer-part indent=8
# ================= نافذة تثبيت اللعبة: النسخة والمكان والفرع والإضافات قبل بدء التنزيل =================
# نافذة واحدة لكل المتاجر، ويظهر فيها ما يخص اللعبة فقط. الخيارات تذهب إلى go(opts) ثم تُحفظ مع التنزيل.
def install_roots(self, store):
    """مجلدات التثبيت المتاحة: مجلد البرنامج المعتاد أولاً، ثم ما أضفته أنت (قرص خارجي مثلاً) إن كان موصولاً."""
    out = [store_games_dir(store)]
    for p in cfg.get("install_roots") or []:
        if p not in out and os.path.isdir(p):
            out.append(p)
    return out


def install_root_last(self, store):
    """آخر مكان ثبّتّ فيه من هذا المتجر، إن كان متاحاً الآن."""
    p = (cfg.get("install_last") or {}).get(store)
    return p if p in self.install_roots(store) else store_games_dir(store)


def install_root_use(self, store, path):
    """يتذكر المكان المختار، ويضيفه للقائمة إن كان جديداً."""
    if path != store_games_dir(store):
        cfg["install_roots"] = [path] + [p for p in cfg.get("install_roots") or [] if p != path][:7]
    cfg["install_last"] = dict(cfg.get("install_last") or {}, **{store: path})
    save_cfg(cfg)


def install_sheet(self, g, go, mac=None):
    """go(opts): dest_root وbranch وdlc_off وshortcut. mac(): اللاعب اختار نسخة الماك (لا تُعرض إن كان None)."""
    d = QtWidgets.QDialog(self)
    d.setWindowTitle("تثبيت اللعبة")
    d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    d.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    d.setFixedWidth(600)
    v = QtWidgets.QVBoxLayout(d)
    v.setContentsMargins(28, 24, 28, 24)
    v.setSpacing(18)
    d.data = None
    steam = g["store"] == "steam"
    via_steam = steam and steamwin_installed() and bool(steamwin_logged_in())  # الفرع والإضافات يقرأها ستيم لويندوز

    def field(title, *ws):
        w = QtWidgets.QWidget()
        l_ = QtWidgets.QVBoxLayout(w)
        l_.setContentsMargins(0, 0, 0, 0)
        l_.setSpacing(8)
        l_.addWidget(ar_label(title, "setGroup"))
        for x in ws:
            l_.addWidget(x) if isinstance(x, QtWidgets.QWidget) else l_.addLayout(x)
        v.addWidget(w)
        return w

    # ---- اللعبة وحجمها ----
    card = QtWidgets.QFrame()
    card.setObjectName("bigCard")
    ch = QtWidgets.QHBoxLayout(card)
    ch.setContentsMargins(16, 16, 16, 16)
    ch.setSpacing(16)
    cov = self.shop_cover(g, lambda: refit())
    cov.setFixedSize(84, 112)
    ch.addWidget(cov)
    cv = QtWidgets.QVBoxLayout()
    cv.setSpacing(4)
    cv.addStretch(1)
    nm = ar_label(g["title"], "cardTitle", True)
    nm.setTextFormat(Qt.TextFormat.PlainText)
    cv.addWidget(nm)
    d.size_lbl = ar_label("", "muted", True)
    cv.addWidget(d.size_lbl)
    cv.addStretch(1)
    ch.addLayout(cv, 1)
    ch.addWidget(label(STORE_NAMES[g["store"]], "acctSub"), 0, Qt.AlignmentFlag.AlignTop)
    v.addWidget(card)

    # ---- نسخة ويندوز أو الماك ----
    d.ver = "win"
    d.ver_seg = None
    if mac is not None:
        d.ver_seg = segment([("win", "نسخة ويندوز"), ("mac", "نسخة الماك")], lambda k: (setattr(d, "ver", k), sync()))
        d.ver_seg.btns["win"].setChecked(True)
        ver_note = ar_label("", "muted", True)
        field("النسخة", d.ver_seg, ver_note)

    # ---- المكان ----
    d.loc = QtWidgets.QComboBox()
    d.loc.setObjectName("pillCombo")
    d.loc.setAccessibleName("مكان التثبيت")
    d.loc.setMinimumHeight(44)
    d.loc.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)

    def fill_loc(sel):
        d.loc.blockSignals(True)
        d.loc.clear()
        for p in self.install_roots(g["store"]):
            d.loc.addItem(make_icon("folder", colors["accent"], 18), "\u2068%s\u2069" % install_root_name(p), p)
        d.loc.setCurrentIndex(max(0, d.loc.findData(sel)))
        d.loc.blockSignals(False)

    def other():
        p = QtWidgets.QFileDialog.getExistingDirectory(d, "اختر مجلد التثبيت", d.loc.currentData())
        if not p:
            return
        p = os.path.abspath(p)
        if not os.access(p, os.W_OK):
            d.free_lbl.setText("لا يستطيع البرنامج الكتابة في هذا المجلد. اختر غيره.")
            set_tone(d.free_lbl, "bad")
            return
        self.install_root_use(g["store"], p)
        fill_loc(p)
        sync()
    fill_loc(self.install_root_last(g["store"]))
    lr = QtWidgets.QHBoxLayout()
    lr.setSpacing(10)
    lr.addWidget(d.loc, 1)
    ob = button("مجلد آخر…", "pillBtn", other, "مثل قرص خارجي")
    ob.setMinimumHeight(44)
    lr.addWidget(ob)
    d.free_lbl = ar_label("", "muted", True)
    loc_w = field("مكان التثبيت", lr, d.free_lbl)

    # ---- الفرع والإضافات (تُملأ بعد قراءة بيانات ستيم) ----
    d.branch = QtWidgets.QComboBox()
    d.branch.setObjectName("pillCombo")
    d.branch.setAccessibleName("إصدار اللعبة")
    d.branch.setMinimumHeight(44)
    d.branch.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    d.branch.addItem("الإصدار الحالي", "public")
    br_w = field("إصدار اللعبة", d.branch,
                 ar_label("الإصدارات الأخرى قديمة أو تجريبية، ينشرها مطوّر اللعبة.", "muted", True))
    br_w.hide()
    d.dlc = {}
    dlc_box = QtWidgets.QFrame()
    dlc_box.setObjectName("bigCard")
    dlc_l = QtWidgets.QVBoxLayout(dlc_box)
    dlc_l.setContentsMargins(16, 12, 16, 12)
    dlc_l.setSpacing(10)
    dlc_w = field("الإضافات التي تملكها", dlc_box)
    dlc_w.hide()

    d.short = QtWidgets.QCheckBox("اختصار على سطح المكتب")
    v.addWidget(d.short)

    row = QtWidgets.QHBoxLayout()
    row.setSpacing(12)
    row.addStretch(1)
    cb = button("إلغاء", "pillBtn", d.reject)
    cb.setMinimumHeight(44)
    d.ok = button("ثبّت", "accentPill", lambda: accept())
    d.ok.setMinimumHeight(44)
    d.ok.setMinimumWidth(140)
    d.ok.setDefault(True)
    row.addWidget(cb)
    row.addWidget(d.ok)
    v.addLayout(row)

    def off():
        return [k for k, x in d.dlc.items() if not x.isChecked()]

    def refit():  # الارتفاع يتبع ما يظهر: النصوص تلتف، فلا يكفي sizeHint
        v.activate()
        d.setFixedHeight(max(v.totalHeightForWidth(d.width()), v.totalMinimumSize().height()))

    def sync(*_):
        try:
            sync_now()
            refit()
        except RuntimeError:  # أُغلقت النافذة
            pass

    def sync_now():
        is_mac = d.ver == "mac"
        if d.ver_seg is not None:
            ver_note.setText("\u200f" + ("ينزّلها تطبيق ستيم في نافذته، وفيه تختار مكانها. قد تكون أسرع في اللعب." if is_mac else
                                         "تنزل وتعمل من داخل البرنامج."))
        loc_w.setVisible(not is_mac)
        br_w.setVisible(not is_mac and d.branch.count() > 1)
        dlc_w.setVisible(not is_mac and bool(d.data and d.data["dlc"]))
        d.short.setVisible(not is_mac)
        d.ok.setText("افتح ستيم" if is_mac else "ثبّت")
        if is_mac:
            d.size_lbl.hide()
            d.ok.setEnabled(True)
            return
        down, disk = steam_install_size(d.data, d.branch.currentData(), off()) if d.data else (0, 0)
        d.size_lbl.setText("\u200f" + ("تنزّل %s، وتشغل %s بعد التثبيت" % (fmt_size(down), fmt_size(disk)) if disk else
                                       "جارٍ قراءة حجمها من ستيم…" if d.busy else "يظهر حجمها عند بدء التنزيل"))
        d.size_lbl.show()
        root = d.loc.currentData()
        free, short_by, where = disk_free(root), 0, ""
        if free is not None and disk > free:
            short_by = disk - free
        elif via_steam and disk and not same_disk(root, steamwin_library()):
            # ستيم يجمع الملفات في مكتبته على قرص الجهاز ثم ينقلها إلى المكان المختار
            home = disk_free(steamwin_library())
            if home is not None and disk > home:
                short_by, where = disk - home, " على قرص الجهاز (ستيم يجهّز اللعبة عليه ثم ينقلها)"
        d.free_lbl.setText("\u200f" + ("المساحة لا تكفي: تحتاج %s أخرى%s" % (fmt_size(short_by), where) if short_by else
                                       "المتاح %s" % fmt_size(free) if free is not None else ""))
        set_tone(d.free_lbl, "bad" if short_by else None)
        d.ok.setEnabled(not short_by)

    def accept():
        if d.ver == "mac":
            d.accept()
            mac()
            return
        self.install_root_use(g["store"], d.loc.currentData())
        opts = {"dest_root": d.loc.currentData(), "branch": d.branch.currentData(), "dlc_off": off(),
                "shortcut": d.short.isChecked()}
        d.accept()
        go(opts)

    def fill(data):
        d.busy, d.data = False, data
        for k, desc, _t in (data or {}).get("branches", [])[1:]:
            d.branch.addItem("\u2068%s\u2069" % (k + (" (%s)" % desc if desc else "")), k)
        rows = (data or {}).get("dlc", [])
        host = QtWidgets.QWidget()
        hl = QtWidgets.QVBoxLayout(host)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(12)
        for x in rows:
            r = QtWidgets.QHBoxLayout()
            r.setSpacing(12)
            c = QtWidgets.QCheckBox()
            c.setProperty("bare", "true")
            c.setChecked(True)
            c.setAccessibleName(x["name"])
            c.setEnabled(bool(x["disk"]))  # بلا ملفات: تفتحها اللعبة وحدها، فلا شيء يُستبعد
            if x["disk"]:
                c.toggled.connect(sync)
                d.dlc[x["id"]] = c
            r.addWidget(c)
            n = ElideLabel(x["name"], "acctName")
            n.setTextFormat(Qt.TextFormat.PlainText)
            n.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
            r.addWidget(n, 1)
            r.addWidget(ar_label(fmt_size(x["down"]) if x["disk"] else "ضمن اللعبة، بلا تنزيل", "acctSub"))
            hl.addLayout(r)
        if len(rows) > 5:
            sc = QtWidgets.QScrollArea()
            sc.setWidgetResizable(True)
            sc.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
            sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            sc.setWidget(host)
            sc.setFixedHeight(190)
            host = sc
        if rows:
            dlc_l.addWidget(host)
        more = (data or {}).get("more")
        if rows and more:
            dlc_l.addWidget(ar_label("ولها %s لا تملكها" % (
                "إضافة أخرى" if more == 1 else "إضافتان" if more == 2 else
                "%d إضافات" % more if more <= 10 else "%d إضافة" % more), "muted", True))
        sync()

    def job():
        data = None
        try:
            data = steam_install_info(g["id"])
        except Exception as ex:  # noqa — بلا بيانات: تبقى النافذة بالمكان وحده
            _diag("steam install info: %r" % ex)

        def done():
            try:
                fill(data)
            except RuntimeError:  # أُغلقت النافذة
                pass
        self.bridge.ui.emit(done)
    d.busy = via_steam
    d.loc.currentIndexChanged.connect(sync)
    d.branch.currentIndexChanged.connect(sync)
    sync()
    if via_steam:
        threading.Thread(target=job, daemon=True).start()
    self.inst_dlg = d
    d.setWindowModality(Qt.WindowModality.WindowModal)
    d.show()
    d.ok.setFocus()
    return d


def install_shortcut(self, root):
    """ينشئ اختصار اللعبة على سطح المكتب بأيقونة من غلافها."""
    e = lib_get(root) or {}
    launcher = os.path.join(CACHE_DIR, "app", "arabizer.py")  # النسخة المثبتة التي تحدّث نفسها
    if not os.path.isfile(launcher):
        launcher = os.path.abspath(sys.argv[0] if sys.argv and sys.argv[0].endswith(".py") else __file__)
    icons = {}
    cov = find_cover(e, allow_net=False)
    img = QtGui.QImage(cov) if cov and os.path.isfile(cov) else QtGui.QImage()
    if not img.isNull():
        n = min(img.width(), img.height())
        img = img.copy((img.width() - n) // 2, (img.height() - n) // 3, n, n)
        for s in (48, 128, 256, 512):
            ba = QtCore.QByteArray()
            bf = QtCore.QBuffer(ba)
            bf.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
            img.scaled(s, s, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).save(bf, "PNG")
            icons[s] = bytes(ba)
    try:
        r = game_shortcut_create(root, e.get("name") or game_name(root), launcher, icons)
        lib_set(root, shortcut=r)  # يُزال مع إلغاء التثبيت
        return r
    except Exception as ex:  # noqa
        _diag("desktop shortcut: %r" % ex)
        self.toast("لم يُنشأ اختصار سطح المكتب", "تأكد أن البرنامج مسموح له بالكتابة على سطح المكتب.", "warn")
        return None
