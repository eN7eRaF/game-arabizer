# @arabizer-part indent=8
# ================= أشكال صفحة اللعبة =================
# open_game يبني قطع الصفحة مرة واحدة (B: الرأس، الحالة، «العب»، المعرض، الأدوات…)، وهنا ترتيبها.
# الشكل يُختار من الإعدادات ← المظهر والمكتبة (GAME_LAYOUTS)، وكل شكل ترتيب مختلف للقطع نفسها:
# ميزة جديدة تُضاف قطعةً في open_game فتظهر في الشكلين، ولا تُكتب مرتين.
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
        for k in ("seg", "settings", "play"):
            put(row, k, 0, Qt.AlignmentFlag.AlignBottom)
        return row
    hub = kind == "hub"
    ar = group("التعريب", ("status", "abtn", "tools", "mid"), True)
    info = group("معلومات اللعبة" if hub else "التشغيل والمعلومات", ("details", "more"), True)
    ach = group("إنجازات ستيم", ("ach",), True)
    play = B.get("play")
    two = QtWidgets.QBoxLayout(QtWidgets.QBoxLayout.Direction.LeftToRight)
    side = QtWidgets.QWidget()
    sl = QtWidgets.QVBoxLayout(side)
    sl.setContentsMargins(0, 0, 0, 0)
    sl.setSpacing(DS_SPACE[4])
    main_l = QtWidgets.QVBoxLayout()
    main_l.setSpacing(DS_SPACE[3])
    if hub:  # لوحة معلومات: الاسم أعلى الصفحة، المعرض وتحته «العب» في وسطه، ثم التعريب؛ ومعلومات اللعبة في لوحة جانبية
        hd = QtWidgets.QVBoxLayout()
        hd.setSpacing(DS_SPACE[1])
        put(hd, "head")
        put(hd, "parts")
        v.addLayout(hd)
        put(main_l, "stage")
        pill = QtWidgets.QFrame()
        pill.setObjectName("playPill")
        pl = QtWidgets.QHBoxLayout(pill)
        pl.setContentsMargins(DS_SPACE[1], DS_SPACE[1], DS_SPACE[1], DS_SPACE[1])
        pl.setSpacing(DS_SPACE[1])
        for k in ("play", "seg", "settings"):
            put(pl, k)
        main_l.addWidget(pill, 0, Qt.AlignmentFlag.AlignHCenter)
        if ar is not None:
            main_l.addWidget(ar)
        for k in ("sample", "desc"):
            put(main_l, k)
        for g in (info, ach):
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
        for g in (ar, info, ach):
            if g is not None:
                sl.addWidget(g)
        for k in ("stage", "sample", "desc"):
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
        two.setDirection(QtWidgets.QBoxLayout.Direction.LeftToRight if wide else QtWidgets.QBoxLayout.Direction.TopToBottom)
        two.setSpacing(DS_SPACE[6] + DS_SPACE[3] if w >= 1080 else DS_SPACE[6] if wide else DS_SPACE[5])
        if wide:
            side.setFixedWidth((420 if BIGMODE["on"] else 360) if w >= 1080 else 320)
        else:
            side.setMinimumWidth(0)
            side.setMaximumWidth(16777215)
        if play is not None:
            play.setFixedWidth(220 if w >= 1080 else 180 if wide else 150)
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
