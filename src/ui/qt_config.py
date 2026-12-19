# @arabizer-part indent=0
# =====================================================================
# 10) الواجهة الحديثة (Qt / PySide6) — تعرض العربية بشكل صحيح على كل الأنظمة ومنها Steam Deck
# =====================================================================
CFG_PATH = os.path.join(os.path.expanduser("~"), ".game_arabizer.json")
UI_FONT_PATH = os.path.join(CACHE_DIR, "fonts", ARABIC_FONT_NAME)

STAGES = ["فحص اللعبة", "تجهيز النصوص", "الترجمة", "التطبيق"]
ENGINE_ICON = {"qsp": "📜", "unity": "🧊", "renpy": "📖", "rpgmaker": "⚔️", "godot4": "🤖", "godot3": "🤖",
               "unreal": "🎬", "gamemaker": "🕹", "custom": "📁", "rgss": "🗡", "twine": "📄", "tyrano": "🎭", "kirikiri": "🌸", "wolf": "🐺"}


def load_cfg():
    try:
        c = json.load(open(CFG_PATH, encoding="utf-8"))
    except Exception:  # noqa
        return {}
    if isinstance(c, dict) and c.get("provider") and c["provider"] not in PROVIDER_SPECS:
        c["provider"] = "google"  # خدمة أُوقفت (مثل GitHub Models التي أغلقتها GitHub في 30 يوليو 2026)
    return c


def save_cfg(cfg, path=None):
    """حفظ آمن: يُكتب لملف مؤقت ثم يُستبدل، فلا يتلف الملف أبداً.
    الملف فيه مفاتيح خدمات الترجمة وتوكن GitHub: يُنشأ بصلاحيات 0600 (صاحبه وحده) على ماك ولينكس،
    والاستبدال يصحّح صلاحيات ملف قديم كان مقروءاً للجميع."""
    path = path or CFG_PATH
    try:
        data = json.dumps(cfg, ensure_ascii=False, indent=1, default=str)
        tmp = path + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(data)
        if os.name != "nt":
            os.chmod(tmp, 0o600)  # ملف مؤقت بقي من حفظ سابق بصلاحيات أوسع: O_CREAT لا يغيّرها
        os.replace(tmp, path)
    except Exception:  # noqa
        pass


def ensure_ui_font():
    """خط عربي للواجهة نفسها (Steam Deck ولينكس غالباً بلا خط عربي)."""
    if os.path.exists(UI_FONT_PATH) and os.path.getsize(UI_FONT_PATH) > 10000:
        return UI_FONT_PATH
    try:
        download(ARABIC_FONT_URL, UI_FONT_PATH, timeout=15)
        return UI_FONT_PATH
    except Exception:  # noqa
        return None


ACCENTS = {  # ألوان التمييز: (داكن، داكن فاتح، خلفية النجاح الداكنة، فاتح، فاتح غامق، خلفية النجاح الفاتحة)
    "mint": ("#7FE3C9", "#9BEBD6", "#22302C", "#1fa971", "#17945f", "#dff3ea"),
    "violet": ("#B8A4FF", "#CBBCFF", "#2A2536", "#7C5CE0", "#6A49D1", "#ECE6FF"),
    "blue": ("#8CC8FF", "#A9D6FF", "#1F2A36", "#2F7BE0", "#2468C4", "#E1EDFC"),
    "orange": ("#FFB37A", "#FFC79B", "#33281F", "#E07A2F", "#C8681F", "#FCEBDD"),
    "pink": ("#FF9EC4", "#FFB8D4", "#36222B", "#D94A86", "#C23A74", "#FBE3EE"),
}
ACCENT_NAMES = {"mint": "نعناعي", "violet": "بنفسجي", "blue": "أزرق", "orange": "برتقالي", "pink": "وردي"}


def qss(theme, accent=None):
    if theme == "light":
        c = dict(bg="#f4f5f8", panel="#ffffff", panel2="#eceef3", text="#15171d", muted="#5f6575",
                 border="#dcdfe7", accent="#1fa971", accent2="#17945f", ok="#1f9d61", warn="#b26b00", bad="#c93c3c",
                 sel="#dff3ea", on_accent="#ffffff", side="#ffffff", okbg="#dff3ea", warnbg="#fbefd9", infobg="#e3e8ff",
                 info="#3346b8", badbg="#fbe1e1", panel3="#e2e5ec", border2="#cfd3dd")
    else:
        # ألوان GameHub (مقيسة من نافذته): رمادي محايد بلا زرقة، وأخضر نعناعي للتمييز
        c = dict(bg="#161618", panel="#1F1F21", panel2="#262628", text="#EDEDEF", muted="#8E939A",
                 border="#2A2B2D", accent="#7FE3C9", accent2="#9BEBD6", ok="#9BEBD6", warn="#F2C94C", bad="#F0A8A8",
                 sel="#303032", on_accent="#121214", side="#1A1A1C", okbg="#22302C", warnbg="#2E2A1A", infobg="#25272C",
                 info="#C9D6EA", badbg="#2E1C1C", panel3="#303032", border2="#343537")
    a = ACCENTS.get(accent or "mint")
    if a and accent and accent != "mint":
        if theme == "light":
            c.update(accent=a[3], accent2=a[4], sel=a[5], okbg=a[5])
        else:
            c.update(accent=a[0], accent2=a[1], ok=a[1], okbg=a[2])
    try:  # سهم القوائم المنسدلة (مثل GameHub)
        chev = os.path.join(CACHE_DIR, "chev_%s.svg" % theme)
        if not os.path.exists(chev):
            os.makedirs(CACHE_DIR, exist_ok=True)
            with open(chev, "w") as f:
                f.write('<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" '
                        'stroke="%s" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">'
                        '<path d="M6 9l6 6 6-6"/></svg>' % c["muted"])
        c["chev"] = chev.replace("\\", "/")
    except OSError:
        c["chev"] = ""
    try:  # مفاتيح التشغيل (on/off) بلون التمييز الحالي
        tg = {}
        off_ = "#C4C8D2" if theme == "light" else "#4A4C52"
        for st, track, knob, x in (("on", c["accent"], "#FFFFFF", 25), ("off", off_, "#FFFFFF", 11)):
            fn = os.path.join(CACHE_DIR, "toggle_%s_%s.svg" % (st, track.lstrip("#")))
            if not os.path.exists(fn):
                os.makedirs(CACHE_DIR, exist_ok=True)
                with open(fn, "w") as f:
                    f.write('<svg xmlns="http://www.w3.org/2000/svg" width="36" height="22" viewBox="0 0 36 22">'
                            '<rect x="0" y="0" width="36" height="22" rx="11" fill="%s"/>'
                            '<circle cx="%d" cy="11" r="8" fill="%s"/></svg>' % (track, x, knob))
            tg[st] = fn.replace("\\", "/")
        c["tog_on"], c["tog_off"] = tg["on"], tg["off"]
    except (OSError, KeyError):
        c["tog_on"] = c["tog_off"] = ""
    light_ = theme == "light"
    c["glass"] = "rgba(255,255,255,0.72)" if light_ else "rgba(30,30,33,0.62)"
    c["glass_sel"] = "rgba(0,0,0,0.07)" if light_ else "rgba(255,255,255,0.10)"
    return c, """
    * { color: %(text)s; }
    QMainWindow, QWidget#root { background: %(bg)s; }
    QFrame#sidebar { background: %(side)s; border-left: 1px solid %(border)s; }
    QToolButton#nav { border: none; border-radius: 12px; padding: 8px 2px; font-size: 11px; color: %(muted)s;
                      background: transparent; }
    QToolButton#nav:hover { background: %(panel2)s; color: %(text)s; }
    QToolButton#nav:checked { background: %(panel2)s; color: %(text)s; font-weight: bold; }
    QLabel#logo { background: %(accent)s; color: %(on_accent)s; border-radius: 12px; font-size: 20px; font-weight: bold; }
    QFrame#hero { border-radius: 20px; }
    QLabel#heroKicker { color: %(accent)s; font-size: 13px; font-weight: bold; background: transparent; }
    QLabel#heroTitle { color: #FFFFFF; font-size: 30px; font-weight: bold; background: transparent; }
    QLabel#heroMeta { color: #C9CDD6; font-size: 13px; background: transparent; }
    QPushButton#heroBack { background: rgba(22,22,24,0.72); color: #FFFFFF; border: none; border-radius: 10px;
                           padding: 8px 14px; }
    QPushButton#play { background: %(accent)s; color: %(on_accent)s; border: none; border-radius: 14px;
                       padding: 14px 34px; font-size: 17px; font-weight: bold; }
    QPushButton#play:hover { background: %(accent2)s; }
    QPushButton#play:disabled { background: %(panel2)s; color: %(muted)s; }
    QPushButton#ghost { background: rgba(31,31,33,0.9); color: #E8EAF0; border: 1px solid #343537; border-radius: 14px;
                        padding: 14px 20px; font-size: 15px; }
    QToolButton#ghostMore { background: rgba(31,31,33,0.9); color: #E8EAF0; border: 1px solid #343537;
                            border-radius: 14px; padding: 12px 16px; font-size: 18px; font-weight: bold; }
    QToolButton#ghostMore::menu-indicator { image: none; }
    QLabel#pill { border-radius: 10px; padding: 3px 10px; font-size: 12px; background: %(panel2)s; color: %(text)s; }
    QLabel#pill[tone="ok"] { background: %(okbg)s; color: %(ok)s; }
    QLabel#pill[tone="warn"] { background: %(warnbg)s; color: %(warn)s; }
    QLabel#pill[tone="info"] { background: %(infobg)s; color: %(info)s; }
    QLabel#pill[tone="bad"] { background: %(badbg)s; color: %(bad)s; }
    QLabel#pill[tone="dark"] { background: rgba(22,22,24,0.85); color: #C9CDD6; }
    QLabel#pill[tone="run"] { background: %(accent)s; color: %(on_accent)s; font-weight: bold; }
    QPushButton#chipBtn { border-radius: 16px; padding: 6px 16px; background: %(panel)s; border: 1px solid %(border)s; }
    QPushButton#chipBtn:checked { background: %(text)s; color: %(bg)s; border-color: %(text)s; font-weight: bold; }
    QPushButton#tab { background: transparent; border: none; border-bottom: 2px solid transparent; border-radius: 0;
                      padding: 10px 16px; font-size: 15px; color: %(muted)s; }
    QPushButton#tab:checked { color: %(text)s; border-bottom: 2px solid %(accent)s; font-weight: bold; }
    QPushButton#flat { background: transparent; border: none; text-align: right; padding: 10px 12px; border-radius: 10px; }
    QPushButton#flat:hover { background: %(panel2)s; }
    QFrame#stat { background: %(panel)s; border: 1px solid %(border)s; border-radius: 14px; }
    QLabel#statVal { font-size: 22px; font-weight: bold; }
    QRadioButton#runOpt { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 12px; padding: 12px; }
    QRadioButton#runOpt:checked { background: %(sel)s; border-color: %(accent)s; }
    QFrame#tile2 { background: transparent; border: none; }
    QLabel#tileCover { border-radius: 14px; }
    QLabel#tileName { font-size: 14px; font-weight: bold; }
    QPushButton#nav { text-align: right; padding: 12px 18px; border: none; border-radius: 10px;
                      font-size: 15px; background: transparent; }
    QPushButton#nav:hover { background: %(panel2)s; }
    QPushButton#nav:checked { background: %(sel)s; color: %(text)s; font-weight: bold; }
    QLabel#brand { font-size: 20px; font-weight: bold; padding: 18px 12px 6px 12px; }
    QLabel#brandSub { color: %(muted)s; padding: 0 12px 16px 12px; }
    QLabel#h1 { font-size: 26px; font-weight: bold; }
    QLabel#h2 { font-size: 18px; font-weight: bold; }
    QLabel#h3 { font-size: 15px; font-weight: bold; padding-top: 8px; }
    QLabel#muted { color: %(muted)s; }
    QFrame#card { background: %(panel)s; border: 1px solid %(border)s; border-radius: 14px; }
    QFrame#drop { background: %(panel)s; border: 2px dashed %(accent)s; border-radius: 18px; }
    QFrame#drop[hover="true"] { background: %(sel)s; }
    QPushButton { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 9px; padding: 8px 14px; }
    QPushButton:hover { border-color: %(accent)s; }
    QPushButton:disabled { color: %(muted)s; }
    QPushButton#primary { background: %(accent)s; border: none; color: %(on_accent)s; font-weight: bold;
                          padding: 14px 28px; font-size: 17px; border-radius: 12px; }
    QPushButton#primary:hover { background: %(accent2)s; }
    QPushButton#accent { background: %(accent)s; border: none; color: %(on_accent)s; font-weight: bold; }
    QPushButton#danger { color: %(bad)s; }
    QPushButton#link { background: transparent; border: none; color: %(accent)s; text-decoration: underline; }
    QLineEdit, QPlainTextEdit, QComboBox, QSpinBox { background: %(panel2)s; border: 1px solid %(border)s;
                          border-radius: 8px; padding: 7px; selection-background-color: %(accent)s; }
    QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus { border-color: %(accent)s; }
    QComboBox QAbstractItemView { background: %(panel)s; selection-background-color: %(sel)s; }
    QProgressBar { background: %(panel2)s; border: none; border-radius: 6px; height: 12px; text-align: center; }
    QProgressBar::chunk { background: %(accent)s; border-radius: 6px; }
    QTableView { background: %(panel)s; alternate-background-color: %(panel2)s; border: 1px solid %(border)s;
                 border-radius: 10px; gridline-color: %(border)s; selection-background-color: %(sel)s;
                 selection-color: %(text)s; }
    QHeaderView::section { background: %(panel2)s; border: none; padding: 8px; font-weight: bold; }
    QLabel#stage { padding: 6px 12px; border-radius: 13px; background: %(panel2)s; color: %(muted)s; }
    QLabel#stage[state="active"] { background: %(accent)s; color: %(on_accent)s; font-weight: bold; }
    QLabel#stage[state="done"] { background: %(sel)s; color: %(ok)s; }
    QLabel#badge { padding: 3px 10px; border-radius: 10px; background: %(panel2)s; color: %(muted)s; }
    QStatusBar { background: %(panel)s; border-top: 1px solid %(border)s; }
    QScrollArea { border: none; background: transparent; }
    QCheckBox { spacing: 8px; }
    QToolTip { background: %(panel)s; border: 1px solid %(border)s; padding: 6px; }
    QListWidget#grid { background: transparent; border: none; }
    QListWidget#grid::item { background: transparent; border: none; }
    QListWidget#grid::item:hover, QListWidget#grid::item:selected { background: transparent; }
    QFrame#tile { background: %(panel)s; border: 1px solid %(border)s; border-radius: 14px; }
    QFrame#tile:hover { border: 2px solid %(accent)s; }
    QFrame#addTile { background: transparent; border: 2px dashed %(border)s; border-radius: 14px; }
    QFrame#addTile:hover { border-color: %(accent)s; background: %(panel)s; }
    QLabel#tileName { font-size: 14px; font-weight: bold; }
    QLabel#chip { background: rgba(0,0,0,0.62); color: white; border-radius: 9px; padding: 3px 9px; font-size: 11px; }
    QToolButton#more { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 9px; padding: 6px 10px;
                       font-weight: bold; }
    QToolButton#more::menu-indicator { image: none; }
    QMenu { background: transparent; border: none; padding: 8px; }
    QMenu::item { padding: 8px 30px; border-radius: 8px; background: transparent; }
    QMenu::item:selected { background: %(glass_sel)s; }
    QMenu::separator { height: 1px; background: rgba(255,255,255,0.08); margin: 6px 10px; }
    QComboBoxPrivateContainer { background: transparent; border: none; }
    QComboBoxPrivateContainer QAbstractItemView { background: transparent; border: none; padding: 6px; outline: 0; }
    QComboBoxPrivateContainer QAbstractItemView::item { padding: 7px 12px; border-radius: 8px; min-height: 22px; }
    QComboBoxPrivateContainer QAbstractItemView::item:selected { background: %(glass_sel)s; color: %(text)s; }
    /* ---- تصميم 5.2 (بأسلوب GameHub) ---- */
    QWidget#scrollBody, QWidget#qt_scrollarea_viewport { background: transparent; }
    QFrame#sideWrap { background: transparent; }
    QFrame#rail { background: %(panel)s; border: 1px solid %(border)s; border-radius: 26px; }
    QToolButton#nav { border: none; border-radius: 14px; background: transparent; padding: 0; }
    QToolButton#nav:hover { background: %(panel2)s; }
    QToolButton#nav:checked { background: %(panel3)s; }
    QFrame#rail { border-radius: 22px; }
    QToolButton#nav { border-radius: 12px; }
    QFrame#navInd { background: %(accent)s; border-radius: 2px; }
    QFrame#railSep { background: %(border)s; margin: 0 8px; }
    QLabel#railName { color: %(text)s; font-size: 15px; font-weight: bold; }
    QPushButton#verLbl { color: %(muted)s; }
    QFrame#toast { background: %(panel)s; border: 1px solid %(border2)s; border-radius: 16px; }
    QFrame#toast[tone="warn"] { border-color: %(warn)s; }
    QLabel#toastIcon { background: %(okbg)s; border-radius: 17px; }
    QLabel#toastIcon[tone="warn"] { background: %(warnbg)s; }
    QLabel#toastIcon[tone="bad"] { background: %(badbg)s; }
    QLabel#toastTitle { font-size: 14px; font-weight: bold; background: transparent; }
    QLabel#toastBody { font-size: 12px; color: %(muted)s; background: transparent; }
    QPushButton#toastBtnMain { background: %(accent)s; color: %(on_accent)s; border: none; border-radius: 10px;
                               padding: 5px 12px; font-weight: bold; }
    QPushButton#toastBtnMain:hover { background: %(accent2)s; }
    QPushButton#toastBtn { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 10px; padding: 5px 12px; }
    QPushButton#toastBtn:hover { background: %(panel3)s; }
    QToolButton#toastX { background: transparent; border: none; border-radius: 11px; }
    QToolButton#toastX:hover { background: %(panel2)s; }
    QLabel#agoPill { background: rgba(10,10,12,0.72); color: #FFFFFF; border-radius: 10px; padding: 4px 10px;
                     font-size: 12px; font-weight: bold; }
    QLabel#infoSub { color: %(muted)s; font-size: 12px; background: transparent; }
    QWidget#onbShade { background: rgba(0,0,0,0.62); }
    QFrame#onbCard { background: %(panel)s; border: 1px solid %(border2)s; border-radius: 24px; }
    QLabel#onbIcon { background: %(accent)s; color: %(on_accent)s; border-radius: 22px; font-size: 32px; font-weight: bold; }
    QLabel#onbTitle { font-size: 22px; font-weight: 800; background: transparent; }
    QLabel#onbBody { font-size: 14px; color: %(muted)s; background: transparent; }
    QFrame#onbDot { background: %(panel3)s; border-radius: 3px; }
    QFrame#onbDot[on="true"] { background: %(accent)s; }
    QPushButton#onbNext { background: %(accent)s; color: %(on_accent)s; border: none; border-radius: 12px;
                          padding: 9px 26px; font-size: 14px; font-weight: bold; }
    QPushButton#onbNext:hover { background: %(accent2)s; }
    QFrame#progCard { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 %(panel)s, stop:1 %(panel2)s);
                      border: 1px solid %(border2)s; border-radius: 16px; }
    QLabel#progTitle { font-size: 15px; font-weight: bold; background: transparent; }
    QLabel#progSub { font-size: 12px; color: %(muted)s; background: transparent; }
    QLabel#progPct { font-size: 22px; font-weight: bold; color: %(accent)s; background: transparent; padding: 0 6px; }
    QToolButton#progBtn, QToolButton#progBtnDanger { background: %(panel2)s; border: 1px solid %(border)s;
                                                     border-radius: 16px; }
    QToolButton#progBtn:hover { background: %(panel3)s; border-color: %(border2)s; }
    QToolButton#progBtnDanger:hover { background: %(badbg)s; border-color: %(bad)s; }
    QFrame#progCard QLabel#stage { padding: 3px 10px; border-radius: 10px; font-size: 11px; }
    QFrame#stageLine { background: %(border2)s; border-radius: 1px; }
    QPushButton#progLink { background: transparent; border: none; color: %(muted)s; font-size: 11px; padding: 0; }
    QPushButton#progLink:hover { color: %(accent)s; }
    QStatusBar { font-size: 11px; }
    QStatusBar QLabel { padding: 0 4px; }
    QLabel#logo { border-radius: 13px; font-size: 19px; }
    QToolButton#logoBtn { background: %(accent)s; color: %(on_accent)s; border: none; border-radius: 13px;
                          font-size: 19px; font-weight: bold; }
    QToolButton#logoBtn[back="true"] { background: %(panel2)s; border: 1px solid %(border2)s; }
    QToolButton#logoBtn[back="true"]:hover { background: %(panel3)s; }
    QFrame#spotPanel { background: %(glass)s; border: 1px solid rgba(255,255,255,0.10); border-radius: 22px; }
    QLineEdit#spotEdit { background: transparent; border: none; font-size: 20px; padding: 6px 4px; }
    QLabel#spotHdr { font-size: 16px; font-weight: bold; }
    QPushButton#spotChip { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 15px;
                           padding: 6px 14px; font-size: 13px; }
    QPushButton#spotChip:hover { background: %(panel3)s; border-color: %(muted)s; }
    QPushButton#spotLink { background: transparent; border: none; color: %(muted)s; font-size: 13px; padding: 4px 6px; }
    QPushButton#spotLink:hover { color: %(text)s; }
    QFrame#spotRow { border-radius: 12px; background: transparent; }
    QFrame#spotRow:hover, QFrame#spotRow[sel="true"] { background: %(panel2)s; }
    QFrame#setNav { background: %(panel)s; border: 1px solid %(border)s; border-radius: 26px; }
    QToolButton#setNavBtn { border: none; border-radius: 14px; background: transparent; padding: 10px 14px;
                            font-size: 14px; color: %(muted)s; text-align: right; }
    QToolButton#setNavBtn:hover { background: %(panel2)s; color: %(text)s; }
    QToolButton#setNavBtn:checked { background: %(panel3)s; color: %(text)s; font-weight: bold; }
    QToolButton#setNavBtn:focus:!checked:!hover { background: transparent; }
    QFrame#setCard { background: %(panel)s; border: 1px solid %(border)s; border-radius: 20px; }
    QLabel#setTitle { font-size: 15px; font-weight: 600; }
    QLabel#setDesc { color: %(muted)s; font-size: 12px; }
    QLabel#setH1 { font-size: 30px; font-weight: 800; }
    QLineEdit#setFind { border-radius: 12px; padding: 7px 10px; }
    QLabel#storeMark { background: rgba(0,0,0,0.55); border: 1px solid rgba(255,255,255,0.18); border-radius: 15px; }
    QFrame#qRow { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 14px; }
    QFrame#qRow[tone="bad"] { border-color: %(bad)s; }
    QLabel#qIcon { font-size: 15px; color: %(warn)s; }
    QLabel#qIcon[tone="bad"] { color: %(bad)s; }
    QFrame#qRow[tone="ai"] { border-color: %(accent)s; }
    QLabel#qIcon[tone="ai"] { color: %(accent)s; }
    QLabel#qText { font-size: 13px; }
    QLabel#qOk { color: %(accent)s; font-size: 13px; padding: 2px 4px; }
    QLabel#glassTitle { font-size: 16px; font-weight: 800; background: transparent; }
    QLabel#glassH { font-size: 13px; font-weight: 700; color: %(muted)s; background: transparent; padding-top: 4px; }
    QPushButton#pillBtn[active="true"] { border-color: %(accent)s; color: %(accent)s; }
    QPushButton#fChip { background: rgba(255,255,255,0.06); border: 1px solid %(border2)s; border-radius: 15px;
        padding: 5px 14px; font-size: 12px; min-height: 20px; }
    QPushButton#fChip:hover { border-color: %(muted)s; }
    QPushButton#fChip:checked { background: %(accent)s; color: %(on_accent)s; border-color: %(accent)s; font-weight: 700; }
    QLabel#emptyIcon { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 32px; }
    QLabel#emptyTitle { font-size: 17px; font-weight: 800; background: transparent; }
    QFrame#emptyState { background: transparent; }
    QFrame#dangerCard QLabel { background: transparent; }
    QFrame#dangerCard QLabel#setTitle { color: %(bad)s; }
    QPushButton#dangerBtn { background: transparent; color: %(bad)s; border: 1px solid %(bad)s; border-radius: 16px;
        padding: 6px 16px; font-weight: 700; min-height: 20px; }
    QPushButton#dangerBtn:hover { background: %(bad)s; color: #FFFFFF; }
    QCheckBox#toggle { spacing: 0px; background: transparent; }
    QCheckBox#toggle::indicator { width: 36px; height: 22px; border: none; background: transparent;
        image: url(%(tog_off)s); }
    QCheckBox#toggle::indicator:checked { image: url(%(tog_on)s); }
    QLabel#setH2 { font-size: 15px; font-weight: 700; color: %(text)s; padding: 6px 4px 0 4px; }
    QLabel#storTotal { font-size: 26px; font-weight: 800; }
    QFrame#storCard { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 16px; }
    QFrame#dangerCard { background: %(badbg)s; border: 1px solid %(bad)s; border-radius: 20px; }
    QLabel#verLbl { color: %(muted)s; font-size: 10px; }
    QComboBox#pillCombo { background: %(panel)s; border: 1px solid %(border2)s; border-radius: 18px;
                          padding: 7px 14px; font-size: 13px; min-height: 22px; }
    QComboBox#pillCombo:hover { border-color: %(muted)s; }
    QComboBox#pillCombo::drop-down { border: none; width: 26px; }
    QComboBox#pillCombo::down-arrow { image: url(%(chev)s); width: 11px; height: 11px; }
    QPushButton#pillBtn { background: %(panel)s; border: 1px solid %(border2)s; border-radius: 18px;
                          padding: 8px 16px; font-size: 13px; min-height: 20px; }
    QPushButton#pillBtn:hover { border-color: %(muted)s; background: %(panel2)s; }
    QPushButton#pillIcon { background: %(panel)s; border: 1px solid %(border2)s; border-radius: 18px;
                           padding: 8px 10px; min-height: 20px; }
    QPushButton#pillIcon:hover { border-color: %(muted)s; background: %(panel2)s; }
    QPushButton#accentPill { background: %(accent)s; color: %(on_accent)s; border: none; border-radius: 18px;
                             padding: 8px 16px; font-size: 13px; font-weight: bold; min-height: 20px; }
    QPushButton#accentPill:hover { background: %(accent2)s; }
    QPushButton#accentPill:disabled { background: %(panel2)s; color: %(muted)s; border: 1px solid %(border2)s; }
    QPushButton#dangerPill { background: transparent; color: %(bad)s; border: 1px solid %(border2)s; border-radius: 18px;
                             padding: 8px 14px; font-size: 13px; min-height: 20px; }
    QPushButton#dangerPill:hover { background: %(badbg)s; }
    QPushButton#warnPill { background: transparent; color: %(warn)s; border: 1px solid %(warn)s; border-radius: 18px;
                           padding: 8px 16px; font-size: 13px; font-weight: bold; min-height: 20px; }
    QPushButton#warnPill:hover { background: %(panel2)s; }
    QLineEdit#searchBox { background: %(panel)s; border: 1px solid %(border2)s; border-radius: 18px;
                          padding: 7px 10px; font-size: 13px; min-height: 22px; }
    QLineEdit#searchBox:focus { border-color: %(accent)s; }
    QFrame#vsep { background: %(border2)s; border: none; }
    QFrame#gcard { background: transparent; border: none; }
    QLabel#cardName { font-size: 13px; font-weight: 500; }
    QFrame#sideHdrLine { background: %(border)s; border: none; }
    QLabel#pctBadge { color: %(warn)s; font-size: 12px; font-weight: bold; }
    QLabel#secTitle { font-size: 20px; font-weight: bold; }
    QLabel#secCount { color: %(muted)s; font-size: 13px; }
    QFrame#hline { background: %(border)s; border: none; }
    QFrame#sideCard { background: %(panel)s; border: 1px solid %(border)s; border-radius: 20px; }
    QLabel#sideTitle { font-size: 15px; font-weight: bold; }
    QLabel#contName { font-size: 14px; font-weight: bold; }
    QFrame#innerCard { background: %(bg)s; border: 1px solid %(border)s; border-radius: 14px; }
    QLabel#statCap { color: %(muted)s; font-size: 11px; }
    QLabel#statBig { font-size: 17px; font-weight: bold; }
    QPushButton#playSmall { background: %(accent)s; color: %(on_accent)s; border: none; border-radius: 16px;
                            padding: 7px 14px; font-size: 13px; font-weight: bold; min-height: 20px; }
    QPushButton#playSmall:hover { background: %(accent2)s; }
    QPushButton#playSmall:disabled { background: %(panel2)s; color: %(muted)s; }
    QLabel#pageTitle { font-size: 28px; font-weight: 800; }
    QToolButton#backBtn { background: %(panel)s; border: 1px solid %(border)s; border-radius: 20px; }
    QToolButton#backBtn:hover { background: %(panel2)s; }
    QFrame#playBar { background: rgba(24,24,26,0.74); border: 1px solid rgba(255,255,255,0.12); border-radius: 35px; }
    QPushButton#playWhite { background: #FFFFFF; color: #1A1A1C; border: none; border-radius: 23px;
                            padding: 0 30px; font-size: 16px; font-weight: bold; min-height: 46px; max-height: 46px; }
    QPushButton#playWhite:hover { background: #E6E9EF; }
    QPushButton#playWhite:disabled { background: #3A3E48; color: #B4BAC6; }
    QPushButton#arabizeBtn { background: %(accent)s; color: %(on_accent)s; border: none; border-radius: 23px;
                             padding: 0 22px; font-size: 15px; font-weight: bold; min-height: 46px; max-height: 46px; }
    QToolButton#dotsBtn { background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.14);
                          border-radius: 23px; }
    QToolButton#dotsBtn:hover { background: rgba(255,255,255,0.14); }
    QToolButton#dotsBtn::menu-indicator { image: none; }
    QScrollArea#thumbStrip, QWidget#thumbHolder { background: transparent; border: none; }
    QPushButton#addThumb { background: rgba(22,22,24,0.72); color: #E8EAF0; border: 1px dashed rgba(255,255,255,0.35);
                           border-radius: 12px; font-size: 12px; }
    QPushButton#addThumb:hover { background: rgba(22,22,24,0.9); border-color: %(accent)s; }
    QFrame#bigCard { background: %(panel)s; border: 1px solid %(border)s; border-radius: 20px; }
    QLabel#cardTitle { font-size: 16px; font-weight: bold; }
    QLabel#bigCount { font-size: 19px; font-weight: bold; }
    QLabel#descText { font-size: 13px; color: %(muted)s; }
    QProgressBar#greenBar { background: %(panel2)s; border: none; border-radius: 4px; }
    QProgressBar#greenBar::chunk { background: %(accent)s; border-radius: 4px; }
    QFrame#infoPanel { background: %(panel)s; border: 1px solid %(border)s; border-radius: 22px; }
    QLabel#infoHead { font-size: 17px; font-weight: bold; }
    QLabel#chipOut { border: 1px solid %(border2)s; border-radius: 12px; padding: 3px 11px; font-size: 12px; }
    QToolButton#chipBrand { border: 1px solid %(border2)s; border-radius: 12px; padding: 3px 10px; font-size: 12px;
        background: transparent; color: %(text)s; }
    QLabel#infoKey { color: %(muted)s; font-size: 13px; }
    QLabel#infoVal { font-size: 13px; font-weight: 600; }
    QFrame#infoSep { background: %(border)s; border: none; }
    QStatusBar { background: %(bg)s; border-top: none; color: %(muted)s; }
    """ % c


