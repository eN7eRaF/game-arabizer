# @arabizer-part indent=8
# ================= أشكال صفحة اللعبة =================
# open_game يبني قطع الصفحة مرة واحدة (B: الرأس، الحالة، «العب»، المعرض، الأدوات…)، وهنا ترتيبها.
# الشكل يُختار من الإعدادات ← المكتبة (GAME_LAYOUTS)، وكل شكل ترتيب مختلف للقطع نفسها:
# ميزة جديدة تُضاف قطعةً في open_game فتظهر في الشكلين، ولا تُكتب مرتين.
# وصفحة اللعبة قبل التنزيل (main_shop_game) تبني القطع نفسها وتمر من هنا: لا شكل خاصاً بها.
def game_head(self, name, sub):
    """اسم اللعبة وتحته سطر نوعها ومطوّرها ومصدرها: (عنوان الاسم، التخطيط)."""
    t = label(name, "gameName", True)
    t.setTextFormat(Qt.TextFormat.PlainText)
    t.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
    hv = QtWidgets.QVBoxLayout()
    hv.setSpacing(6)
    hv.addWidget(t)
    sl = ar_label(sub, "pageSub", True)
    sl.setTextFormat(Qt.TextFormat.PlainText)
    hv.addWidget(sl)
    return t, hv

def game_cover(self, path, name):
    """الغلاف الصغير بجانب الاسم (الشكل المدمج)."""
    c = WideArt(8)
    c.set_image(path, name)
    c.setFixedSize(54, 72)
    return c

def game_facts(self, rows):
    """جدول معلومات اللعبة: (الجدول، {الاسم: (عنوانه، قيمته)}). القيمة نص أو عنصر جاهز."""
    dg = QtWidgets.QGridLayout()
    dg.setHorizontalSpacing(20)
    dg.setVerticalSpacing(8)
    dg.setColumnStretch(1, 1)
    out = {}
    for r, (k, x) in enumerate(rows):
        kl = label(k, "gpKey")
        if isinstance(x, str):
            x = label(x, "gpVal", True)
            x.setTextFormat(Qt.TextFormat.PlainText)
        x.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
        dg.addWidget(kl, r, 0, Qt.AlignmentFlag.AlignTop)
        dg.addWidget(x, r, 1)
        out[k] = (kl, x)
    return dg, out

def game_about(self, text, root=None, tags=()):
    """بطاقة «عن اللعبة»: الوصف مترجماً وزر أصله، وتحته الوسوم."""
    dc = QtWidgets.QFrame()
    dc.setObjectName("bigCard")
    dl = QtWidgets.QVBoxLayout(dc)
    dl.setContentsMargins(26, 22, 26, 22)
    dl.setSpacing(10)
    dh = QtWidgets.QHBoxLayout()
    dh.addWidget(label("عن اللعبة", "cardTitle"))
    dh.addStretch(1)
    dl.addLayout(dh)
    if text:
        dd, sw = self.desc_translated(text, root)
        dh.addWidget(sw)
        dl.addWidget(dd)
    if tags:
        tw = QtWidgets.QWidget()
        fl = FlowLayout(tw, 8)
        for b in tags:
            fl.addWidget(b)
        dl.addWidget(tw)
    return dc

def game_layout(self, kind, B, v, title, name):
    """يرتّب قطع صفحة اللعبة في v حسب الشكل، ويعيد دالة الملاءمة مع عرض النافذة."""
    def put(lay, key, *a):
        x = B.get(key)
        if x is None:
            return
        if isinstance(x, QtWidgets.QLayout):
            lay.addLayout(x, *a[:1])
        else:
            lay.addWidget(x, *a)

    def group(title_, keys, card):
        if not any(B.get(k) is not None for k in keys):
            return None
        w = QtWidgets.QFrame()
        if card:
            w.setObjectName("bigCard")
        gl = QtWidgets.QVBoxLayout(w)
        m = DS_SPACE[4] if card else 0
        gl.setContentsMargins(m, m, m, m)
        gl.setSpacing(DS_SPACE[3])
        gl.addWidget(label(title_, "setGroup"))
        for k in keys:
            put(gl, k)
        return w

    def actions():  # الغلاف والاسم يميناً، و«بالعربية/الأصلية» و«إعدادات اللعبة» و«العب» في الطرف الآخر
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(DS_SPACE[2])
        put(row, "cover", 0, Qt.AlignmentFlag.AlignVCenter)
        hd = QtWidgets.QVBoxLayout()
        hd.setSpacing(DS_SPACE[1])
        put(hd, "head")
        put(hd, "parts")
        row.addLayout(hd, 1)
        for k in ("seg", "settings", "more", "play"):
            put(row, k, 0, Qt.AlignmentFlag.AlignBottom)
        return row
    hub = kind == "hub"
    ar = group("التعريب", ("status", "abtn", "tools", "mid"), True)
    info = group("معلومات اللعبة" if hub else B.get("info_title") or "التشغيل والمعلومات", ("details",), True)
    links = group("روابط التنزيل", ("links",), True)
    dl = group("التنزيل", ("dl",), True)
    ach = group(B.get("ach_title") or "الإنجازات", ("ach",), True)
    play = B.get("play")
    two = QtWidgets.QBoxLayout(QtWidgets.QBoxLayout.Direction.LeftToRight)
    side = QtWidgets.QWidget()
    sl = QtWidgets.QVBoxLayout(side)
    sl.setContentsMargins(0, 0, 0, 0)
    sl.setSpacing(DS_SPACE[4])
    main_l = QtWidgets.QVBoxLayout()
    main_l.setSpacing(DS_SPACE[3])
    pill = None
    if hub:  # لوحة معلومات: الاسم أعلى الصفحة، المعرض وتحته «العب» في وسطه؛ والتعريب ومعلومات اللعبة في لوحة جانبية
        hd = QtWidgets.QVBoxLayout()
        hd.setSpacing(DS_SPACE[1])
        put(hd, "head")
        put(hd, "parts")
        v.addLayout(hd)
        if dl is not None:
            v.addWidget(dl)
        put(main_l, "stage")
        pill = QtWidgets.QFrame()
        pill.setObjectName("playPill")
        pl = QtWidgets.QHBoxLayout(pill)
        pl.setContentsMargins(DS_SPACE[1], DS_SPACE[1], DS_SPACE[1], DS_SPACE[1])
        pl.setSpacing(DS_SPACE[1])
        for k in ("play", "seg", "settings", "more"):
            put(pl, k)
        main_l.addWidget(pill, 0, Qt.AlignmentFlag.AlignHCenter)
        for k in ("sample", "desc", "addons"):
            put(main_l, k)
        for g in (ar, info, links, ach):  # التعريب بجانب المعرض: تحته كان يُقصّ أسفل النافذة، واللوحة فارغة بجانبه
            if g is not None:
                sl.addWidget(g)
        two.addLayout(main_l, 1)  # المعرض في بداية السطر، واللوحة في آخره
        two.addWidget(side, 0, Qt.AlignmentFlag.AlignTop)
    else:  # مدمج: شريط الغلاف والاسم و«العب»، ثم المعرض وبجانبه بطاقتا التعريب والتشغيل
        v.addLayout(actions())
        ln = QtWidgets.QFrame()
        ln.setObjectName("hline")
        ln.setFixedHeight(1)
        v.addWidget(ln)
        if dl is not None:  # بعرض الصفحة: ما ينتظره اللاعب الآن
            v.addWidget(dl)
        for g in (ar, info, links, ach):
            if g is not None:
                sl.addWidget(g)
        for k in ("stage", "sample", "desc", "addons"):
            put(main_l, k)
        two.addWidget(side, 0, Qt.AlignmentFlag.AlignTop)  # الأول = بداية السطر (اليمين)
        two.addLayout(main_l, 1)
    sl.addStretch(1)
    main_l.addStretch(1)
    v.addLayout(two)

    def fit(w):
        m = 48 if w >= 900 else 28
        v.setContentsMargins(m, 28, m, 40)
        wide = w >= 880
        if play is not None:
            play.ensurePolished()  # نص أطول من «العب» («ثبّت (نسخة ويندوز)») يوسّع زره ولا يُقصّ
            play.setFixedWidth(max(220 if w >= 1080 else 180 if wide else 150, play.sizeHint().width()))
        if pill is not None:
            # شريط «العب» لا يضيق عن أزراره: إن لم يتسع بجانب اللوحة نزلت تحته، وإلا خرجت الصفحة عن النافذة
            pill.layout().activate()
            free = w - 2 * m - 320 - DS_SPACE[6] - (pill.sizeHint().width() - play.width() if play is not None else 0)
            step = play is not None and play.property("pstate") == "starting"  # خطوة عابرة طويلة لا تقلب ترتيب الصفحة
            wide = wide and free >= (180 if step else play.width() if play is not None else 0)
            if wide and step:
                play.setFixedWidth(min(play.width(), free))
            if not BIGMODE["on"]:  # الاسم فوق المعرض و«العب» تحته: كلاهما ظاهر بلا تمرير
                B["stage"].set_max_h(min(620, max(240, self.height() - 290)))
            if ar is not None:  # نافذة ضيقة: التعريب تحت «العب» مباشرة، لا بعد الوصف الطويل
                to, at = (sl, 0) if wide else (main_l, main_l.indexOf(pill) + 1)
                if to.indexOf(ar) < 0:
                    (main_l if wide else sl).removeWidget(ar)
                    to.insertWidget(at, ar)
        two.setDirection(QtWidgets.QBoxLayout.Direction.LeftToRight if wide else QtWidgets.QBoxLayout.Direction.TopToBottom)
        two.setSpacing(DS_SPACE[6] + DS_SPACE[3] if w >= 1080 else DS_SPACE[6] if wide else DS_SPACE[5])
        if wide:
            side.setFixedWidth((420 if BIGMODE["on"] else 360) if w >= 1080 else 320)
        else:
            side.setMinimumWidth(0)
            side.setMaximumWidth(16777215)
        lg = "1" if len(name) * (1 if w >= 1080 else 1.3) > 40 else "0"  # الاسم الطويل: خط أصغر
        if title.property("long") != lg:
            title.setProperty("long", lg)
            repolish(title)
    return fit

def game_layout_kind(self):
    """الشكل المختار، أو الافتراضي إن لم يُختر أو كان شكلاً أُزيل."""
    k = cfg.get("game_layout")
    return k if k in dict(GAME_LAYOUTS) else GAME_LAYOUTS[0][0]

def game_layout_combo(self):
    """قائمة «شكل صفحة اللعبة» في الإعدادات."""
    cb = QtWidgets.QComboBox()
    for k, t_ in GAME_LAYOUTS:
        cb.addItem(t_, k)
    cb.setCurrentIndex(max(0, cb.findData(self.game_layout_kind())))

    def _pick(*_):  # الصفحة المفتوحة تُبنى بالشكل الجديد حين ترجع إليها (on_page_changed)
        cfg["game_layout"] = cb.currentData()
        save_cfg(cfg)
    cb.activated.connect(_pick)
    self.game_layout_cb = cb
    return cb
