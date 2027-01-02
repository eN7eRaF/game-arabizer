# @arabizer-part indent=0
# =====================================================================
# 10) الواجهة الحديثة (Qt / PySide6) — تعرض العربية بشكل صحيح على كل الأنظمة ومنها Steam Deck
# =====================================================================
CFG_PATH = os.path.join(os.path.expanduser("~"), ".game_arabizer.json")
UI_FONT_PATH = os.path.join(CACHE_DIR, "fonts", ARABIC_FONT_NAME)
# خط الواجهة: IBM Plex Sans Arabic (رخصة OFL) بأوزانه الأربعة، من نسخة ثابتة في مستودع خطوط Google مع بصمة كل ملف
UI_PLEX_URL = ("https://raw.githubusercontent.com/google/fonts/ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/"
               "ofl/ibmplexsansarabic/IBMPlexSansArabic-%s.ttf")
UI_PLEX = {"Light": "0af9d1effbb36ff74d13c64f752c771ecb9162a451cf151c5425f4d00d4daa7c",
           "Regular": "6f611412270a132bbac838da9259d4c68569b4175f3b3b8fa3fa36a30b56dab9",
           "Medium": "b8363ab9f733dfa4f8e96b8b2102c24b5cf4110fb96d1d3d9a9412f6fb49cf74",
           "SemiBold": "597bd5502e5997be4414e4c9c88834b30ff3784250c84f20bce2b20e53ebd467"}

STAGES = ["فحص اللعبة", "تجهيز النصوص", "الترجمة", "التطبيق"]


CFG_ACCOUNTS = ("itch_key", "itch_user", "f95_cookie", "f95_user")  # حسابات يكتبها الدخول والخروج وحدهما


class UiCfg(dict):
    """إعدادات الواجهة: نسخة في الذاكرة تُكتب كلها مع كل خيار. حفظها لا يمس الحسابات: كان يعيد حساباً خرج منه
    اللاعب، ويمحو دخولاً جديداً."""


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
    if isinstance(cfg, UiCfg):
        disk = load_cfg()
        cfg = dict({k: v for k, v in cfg.items() if k not in CFG_ACCOUNTS}, **{k: disk[k] for k in CFG_ACCOUNTS if k in disk})
    try:
        data = json.dumps(cfg, ensure_ascii=False, indent=1, default=str)
        tmp = path + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(data)
        if os.name != "nt":
            os.chmod(tmp, 0o600)  # ملف مؤقت بقي من حفظ سابق بصلاحيات أوسع: O_CREAT لا يغيّرها
        replace_busy(tmp, path)
    except Exception as ex:  # noqa
        print("save_cfg: لم تُحفظ الإعدادات: %r" % (ex,))


def _plex_path(weight):
    return os.path.join(CACHE_DIR, "fonts", "ui", "IBMPlexSansArabic-%s.ttf" % weight)


def _plex_ok(path, sha):
    import hashlib
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest() == sha
    except OSError:
        return False


def ensure_plex_fonts():
    """ملفات IBM Plex Sans Arabic الأربعة (تُنزَّل معاً مرة واحدة)، أو [] إن نقص وزن: خط ناقص الأوزان يفسد العناوين."""
    def get(weight, sha):
        dst = _plex_path(weight)
        if _plex_ok(dst, sha):
            return
        part = dst + ".part"
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            download(UI_PLEX_URL % weight, part, timeout=15, curl_timeout=30)
            if _plex_ok(part, sha):
                os.replace(part, dst)
        except Exception:  # noqa — بلا إنترنت: خط الرجوع
            pass
    ths = [threading.Thread(target=get, args=kv, daemon=True) for kv in UI_PLEX.items()]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    return [_plex_path(w) for w in UI_PLEX] if all(_plex_ok(_plex_path(w), h) for w, h in UI_PLEX.items()) else []


def ensure_ui_font():
    """خطوط الواجهة: Plex، وإلا Noto العربي (Steam Deck ولينكس غالباً بلا خط عربي)، وإلا [] فيبقى خط النظام."""
    fonts = ensure_plex_fonts()
    if fonts:
        return fonts
    if os.path.exists(UI_FONT_PATH) and os.path.getsize(UI_FONT_PATH) > 10000:
        return [UI_FONT_PATH]
    try:
        download(ARABIC_FONT_URL, UI_FONT_PATH, timeout=15)
        return [UI_FONT_PATH]
    except Exception:  # noqa
        return []


def ar_n(n, one, two, few, many, hundred=None):
    """العدد مع معدوده: ar_n(35, "لعبة واحدة", "لعبتان", "ألعاب", "لعبة") ← «35 لعبة»، و3 ← «3 ألعاب»."""
    if n in (1, 2):
        return one if n == 1 else two
    r = n % 100
    return "{:,} {}".format(n, few if 3 <= r <= 10 else many if r > 10 else (hundred or many))


def ar_texts(n):
    return ar_n(n, "نص واحد", "نصان", "نصوص", "نصاً", "نص")


def job_eta_text(elapsed, done, total):
    """«بقي نحو 6 دقائق» من سرعة الترجمة حتى الآن، أو "" إن لم يمضِ ما يكفي للتقدير."""
    if not (0 < done < total) or elapsed < 4:
        return ""
    left = elapsed / done * (total - done)
    if left < 60:
        return "بقي أقل من دقيقة"
    m = int(round(left / 60))
    if m < 60:
        return "بقي نحو " + ar_n(m, "دقيقة", "دقيقتين", "دقائق", "دقيقة")
    return "بقي نحو " + ar_n(int(round(m / 60)), "ساعة", "ساعتين", "ساعات", "ساعة")


ACCENTS = {  # ألوان التمييز: (داكن، داكن فاتح، خلفية النجاح الداكنة، فاتح، فاتح غامق، خلفية النجاح الفاتحة)
    "gold": ("#E0BC72", "#ECCB88", "#242527", "#8F6B1F", "#785916", "#F4EAD3"),
    "mint": ("#7FE3C9", "#9BEBD6", "#22302C", "#1fa971", "#17945f", "#dff3ea"),
    "violet": ("#B8A4FF", "#CBBCFF", "#2A2536", "#7C5CE0", "#6A49D1", "#ECE6FF"),
    "blue": ("#8CC8FF", "#A9D6FF", "#1F2A36", "#2F7BE0", "#2468C4", "#E1EDFC"),
    "orange": ("#FFB37A", "#FFC79B", "#33281F", "#E07A2F", "#C8681F", "#FCEBDD"),
    "pink": ("#FF9EC4", "#FFB8D4", "#36222B", "#D94A86", "#C23A74", "#FBE3EE"),
}
ACCENT_NAMES = {"gold": "ذهبي", "mint": "نعناعي", "violet": "بنفسجي", "blue": "أزرق", "orange": "برتقالي", "pink": "وردي"}


def qss(theme, accent=None):
    c = ds_palette(theme)  # السطوح والنص والحدود من لغة التصميم
    a = ACCENTS.get(accent) or ACCENTS["gold"]
    if theme == "light":
        c.update(accent=a[3], accent2=a[4], sel=a[5], okbg=a[5])
    else:
        c.update(accent=a[0], accent2=a[1], okbg=a[2])
    try:  # سهم القوائم المنسدلة (مثل GameHub)
        chev = os.path.join(CACHE_DIR, "chev_%s.svg" % c["muted"].lstrip("#"))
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
        off_, knob_ = ("#C4C8D2", "#FFFFFF") if theme == "light" else (c["panel3"], c["muted"])
        c["sw_off"], c["sw_knob"] = off_, knob_
        # الواجهة من اليمين لليسار: «يعمل» = المقبض يساراً
        for st, track, knob, x in (("on", c["accent"], c["on_accent"], 11), ("off", off_, knob_, 27)):
            fn = os.path.join(CACHE_DIR, "switch_%s_%s.svg" % (st, track.lstrip("#")))
            if not os.path.exists(fn):
                os.makedirs(CACHE_DIR, exist_ok=True)
                with open(fn, "w") as f:
                    f.write('<svg xmlns="http://www.w3.org/2000/svg" width="38" height="22" viewBox="0 0 38 22">'
                            '<rect x="0" y="0" width="38" height="22" rx="11" fill="%s"/>'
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
    QToolButton#nav { border: none; border-radius: 12px; padding: 8px 2px; font-size: 12px; color: %(muted)s;
                      background: transparent; }
    QToolButton#nav:hover { background: %(panel2)s; color: %(text)s; }
    QToolButton#nav:checked { background: %(panel2)s; color: %(text)s; font-weight: 500; }
    QLabel#logo { background: %(accent)s; color: %(on_accent)s; border-radius: 12px; font-size: 20px; font-weight: 600; }
    QFrame#hero { border-radius: 20px; }
    QLabel#heroKicker { color: %(accent)s; font-size: 13px; font-weight: 600; background: transparent; }
    QLabel#heroTitle { color: #FFFFFF; font-size: 26px; font-weight: 600; background: transparent; }
    QLabel#heroMeta { color: #C9CDD6; font-size: 13px; background: transparent; }
    QPushButton#heroBack { background: rgba(22,22,24,0.72); color: #FFFFFF; border: none; border-radius: 8px;
                           padding: 8px 14px; }
    QPushButton#ghost { background: rgba(31,31,33,0.9); color: #E8EAF0; border: 1px solid #343537; border-radius: 12px;
                        padding: 14px 20px; font-size: 14px; }
    QToolButton#ghostMore { background: rgba(31,31,33,0.9); color: #E8EAF0; border: 1px solid #343537;
                            border-radius: 12px; padding: 12px 16px; font-size: 20px; font-weight: 600; }
    QToolButton#ghostMore::menu-indicator { image: none; }
    QLabel#pill { border-radius: 12px; padding: 4px 10px; font-size: 12px; background: %(panel2)s; color: %(muted)s; }
    QLabel#pill[tone="ok"] { background: %(okbg)s; color: %(ok)s; }
    QLabel#pill[tone="warn"] { background: %(warnbg)s; color: %(warn)s; }
    QLabel#pill[tone="info"] { background: %(infobg)s; color: %(info)s; }
    QLabel#pill[tone="bad"] { background: %(badbg)s; color: %(bad)s; }
    QLabel#pill[tone="dark"] { background: rgba(22,22,24,0.85); color: #C9CDD6; }
    QLabel#pill[tone="run"] { background: %(accent)s; color: %(on_accent)s; font-weight: 600; }
    QPushButton#chipBtn { border-radius: 16px; padding: 6px 16px; background: %(panel)s; border: 1px solid %(border)s; }
    QPushButton#chipBtn:checked { background: %(text)s; color: %(bg)s; border-color: %(text)s; font-weight: 600; }
    QPushButton#tab { background: transparent; border: none; border-bottom: 2px solid transparent; border-radius: 0;
                      padding: 10px 16px; font-size: 14px; color: %(muted)s; }
    QPushButton#tab:checked { color: %(text)s; border-bottom: 2px solid %(text)s; font-weight: 500; }
    QPushButton#flat { background: transparent; border: none; text-align: left; padding: 10px 12px; border-radius: 8px; }
    QPushButton#flat:hover { background: %(panel2)s; }
    QFrame#stat { background: %(panel)s; border: 1px solid %(border)s; border-radius: 16px; }
    QLabel#statVal { font-size: 20px; font-weight: 300; }
    QFrame#tile2 { background: transparent; border: none; }
    QLabel#tileCover { border-radius: 12px; }
    QLabel#tileName { font-size: 14px; font-weight: 500; }
    QPushButton#nav { text-align: right; padding: 12px 18px; border: none; border-radius: 8px;
                      font-size: 14px; background: transparent; }
    QPushButton#nav:hover { background: %(panel2)s; }
    QPushButton#nav:checked { background: %(sel)s; color: %(text)s; font-weight: 600; }
    QLabel#brand { font-size: 20px; font-weight: 600; padding: 18px 12px 6px 12px; }
    QLabel#brandSub { color: %(muted)s; padding: 0 12px 16px 12px; }
    QLabel#h1 { font-size: 26px; font-weight: 300; }
    QLabel#h2 { font-size: 16px; font-weight: 500; }
    QLabel#h3 { font-size: 14px; font-weight: 500; padding-top: 8px; }
    QLabel#muted { color: %(muted)s; }
    QFrame#card { background: %(panel)s; border: 1px solid %(border)s; border-radius: 16px; }
    QFrame#drop { background: %(panel)s; border: 2px dashed %(accent)s; border-radius: 16px; }
    QFrame#drop[hover="true"] { background: %(sel)s; }
    /* ---- الأزرار الأربعة: ذهبي (التعريب والتشغيل)، أبيض (أضف واحفظ)، ثانوي بحدّ فقط، وهادئ بنص فقط ---- */
    QPushButton { background: transparent; color: %(text)s; border: 1px solid %(border2)s; border-radius: 12px;
                  padding: 8px 12px; font-size: 14px; }
    QPushButton:hover { background: %(panel2)s; }
    QPushButton:focus { border-color: %(accent)s; }
    QPushButton:disabled { color: %(faint)s; border-color: %(border)s; }
    QPushButton#pillBtn, QPushButton#dangerPill, QPushButton#warnPill, QPushButton#pillIcon, QPushButton#accentPill,
    QPushButton#accent, QPushButton#wizNext, QPushButton#wizCodeGo, QPushButton#playSmall, QPushButton#white { min-height: 40px; padding: 0 16px; }
    QPushButton#pillIcon { padding: 0 11px; }
    QPushButton#accentPill, QPushButton#accent, QPushButton#wizNext, QPushButton#wizCodeGo, QPushButton#playSmall, QPushButton#primary {
        background: %(accent)s; color: %(on_accent)s; border-color: %(accent)s; font-weight: 600; }
    QPushButton#accentPill:hover, QPushButton#accent:hover, QPushButton#wizNext:hover, QPushButton#wizCodeGo:hover, QPushButton#playSmall:hover, QPushButton#primary:hover {
        background: %(accent2)s; border-color: %(accent2)s; }
    QPushButton#primary { min-height: 52px; padding: 0 28px; font-size: 16px; }
    QPushButton#white { background: %(text)s; color: %(bg)s; border-color: %(text)s; font-weight: 600; }
    QPushButton#white:hover { background: %(muted)s; border-color: %(muted)s; }
    QPushButton#white::menu-indicator { image: none; }
    QPushButton#accentPill:focus, QPushButton#accent:focus, QPushButton#wizNext:focus, QPushButton#wizCodeGo:focus, QPushButton#playSmall:focus, QPushButton#primary:focus,
    QPushButton#white:focus { border-color: %(muted)s; }
    QPushButton#accentPill:disabled, QPushButton#accent:disabled, QPushButton#wizNext:disabled, QPushButton#wizCodeGo:disabled, QPushButton#playSmall:disabled,
    QPushButton#primary:disabled, QPushButton#white:disabled {
        background: %(panel2)s; color: %(faint)s; border-color: %(border)s; }
    QPushButton#danger, QPushButton#dangerPill { color: %(bad)s; }
    QPushButton#danger:hover, QPushButton#dangerPill:hover { background: %(badbg)s; }
    QPushButton#warnPill { color: %(warn)s; }
    QPushButton#link { background: transparent; border-color: transparent; color: %(muted)s; }
    QPushButton#link:hover { color: %(text)s; }
    QLineEdit, QPlainTextEdit, QComboBox, QSpinBox { background: %(panel)s; border: 1px solid %(border)s;
                          border-radius: 12px; padding: 8px 12px; selection-background-color: %(accent)s; }
    QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus { border-color: %(accent)s; }
    QComboBox QAbstractItemView { background: %(panel)s; selection-background-color: %(sel)s; }
    QProgressBar { background: %(panel2)s; border: none; border-radius: 4px; height: 12px; text-align: center; }
    QProgressBar::chunk { background: %(accent)s; border-radius: 4px; }
    QTableView { background: %(panel)s; alternate-background-color: %(panel2)s; border: 1px solid %(border)s;
                 border-radius: 8px; gridline-color: %(border)s; selection-background-color: %(sel)s;
                 selection-color: %(text)s; }
    QHeaderView::section { background: %(panel2)s; border: none; padding: 8px; font-weight: 600; }
    QLabel#badge { padding: 3px 10px; border-radius: 8px; background: %(panel2)s; color: %(muted)s; }
    QLabel#badgeBig { padding: 3px 10px; border-radius: 8px; background: %(accent)s; color: %(on_accent)s; font-weight: 600; }
    QScrollArea { border: none; background: transparent; }
    QToolTip { background: %(panel)s; border: 1px solid %(border)s; padding: 6px; }
    QListWidget#grid { background: transparent; border: none; }
    QListWidget#grid::item { background: transparent; border: none; }
    QListWidget#grid::item:hover, QListWidget#grid::item:selected { background: transparent; }
    QFrame#tile { background: %(panel)s; border: 1px solid %(border)s; border-radius: 12px; }
    QFrame#tile:hover { border: 2px solid %(accent)s; }
    QFrame#addTile { background: transparent; border: 2px dashed %(border)s; border-radius: 12px; }
    QFrame#addTile:hover { border-color: %(accent)s; background: %(panel)s; }
    QLabel#tileName { font-size: 14px; font-weight: 600; }
    QLabel#chip { background: rgba(0,0,0,0.62); color: white; border-radius: 8px; padding: 3px 9px; font-size: 12px; }
    QToolButton#more { background: transparent; border: 1px solid %(border2)s; border-radius: 12px; padding: 8px 12px;
                       font-size: 14px; }
    QToolButton#more:hover { background: %(panel2)s; }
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
    QFrame#rail { background: %(side)s; border: none; border-left: 1px solid %(border)s; border-radius: 0; }
    QFrame#railJob { background: transparent; }
    QLabel#railJobTxt { color: %(muted)s; font-size: 13px; }
    QLabel#railJobName { font-size: 13px; font-weight: 500; }
    QToolButton#nav { border: none; border-radius: 8px; background: transparent; padding: 0; }
    QToolButton#nav:hover { background: %(panel2)s; }
    QToolButton#nav:checked { background: transparent; }
    QLabel#railName { color: %(text)s; font-size: 16px; font-weight: 600; }
    QPushButton#verLbl { color: %(faint)s; background: transparent; border: none; padding: 2px 0; font-size: 12px; }
    QPushButton#verLbl:hover { color: %(text)s; }
    QFrame#toast { background: %(panel)s; border: 1px solid %(border2)s; border-radius: 16px; }
    QFrame#toast[tone="warn"] { border-color: %(warn)s; }
    QLabel#toastIcon { background: %(okbg)s; border-radius: 16px; }
    QLabel#toastIcon[tone="warn"] { background: %(warnbg)s; }
    QLabel#toastIcon[tone="bad"] { background: %(badbg)s; }
    QLabel#toastTitle { font-size: 14px; font-weight: 600; background: transparent; }
    QLabel#toastBody { font-size: 12px; color: %(muted)s; background: transparent; }
    QPushButton#toastBtnMain { background: %(accent)s; color: %(on_accent)s; border: none; border-radius: 8px;
                               padding: 5px 12px; font-weight: 600; }
    QPushButton#toastBtnMain:hover { background: %(accent2)s; }
    QPushButton#toastBtn { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 8px; padding: 5px 12px; }
    QPushButton#toastBtn:hover { background: %(panel3)s; }
    QToolButton#toastX { background: transparent; border: none; border-radius: 8px; }
    QToolButton#toastX:hover { background: %(panel2)s; }
    QLabel#infoSub { color: %(muted)s; font-size: 13px; background: transparent; }
    QWidget#onbShade { background: rgba(0,0,0,0.62); }
    QFrame#onbCard { background: %(panel)s; border: 1px solid %(border2)s; border-radius: 24px; }
    QLabel#onbIcon { background: %(accent)s; color: %(on_accent)s; border-radius: 22px; font-size: 32px; font-weight: 600; }
    QLabel#onbTitle { font-size: 20px; font-weight: 600; background: transparent; }
    QLabel#onbBody { font-size: 14px; color: %(muted)s; background: transparent; }
    QFrame#onbDot { background: %(panel3)s; border-radius: 3px; }
    QFrame#onbDot[on="true"] { background: %(accent)s; }
    QPushButton#onbNext { background: %(accent)s; color: %(on_accent)s; border: none; border-radius: 12px;
                          padding: 9px 26px; font-size: 14px; font-weight: 600; }
    QPushButton#onbNext:hover { background: %(accent2)s; }
    QToolButton#progBtn { background: %(panel2)s; border: 1px solid %(border)s;
                                                     border-radius: 16px; }
    QToolButton#progBtn:hover { background: %(panel3)s; border-color: %(border2)s; }
    QPushButton#progLink { background: transparent; border: none; color: %(muted)s; font-size: 12px; padding: 0; }
    QPushButton#progLink:hover { color: %(accent)s; }
    QLabel#logo { border-radius: 12px; font-size: 20px; }
    QToolButton#logoBtn { background: %(accent)s; color: %(on_accent)s; border: none; border-radius: 8px;
                          font-size: 16px; font-weight: 600; padding: 0; }
    QFrame#spotPanel { background: %(glass)s; border: 1px solid rgba(255,255,255,0.10); border-radius: 22px; }
    QLineEdit#spotEdit { background: transparent; border: none; font-size: 20px; padding: 6px 4px; }
    QLabel#spotHdr { font-size: 16px; font-weight: 500; }
    QPushButton#spotChip { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 12px;
                           padding: 6px 14px; font-size: 13px; }
    QPushButton#spotChip:hover { background: %(panel3)s; border-color: %(muted)s; }
    QPushButton#spotLink { background: transparent; border: none; color: %(muted)s; font-size: 13px; padding: 4px 6px; }
    QPushButton#spotLink:hover { color: %(text)s; }
    QFrame#spotRow { border-radius: 12px; background: transparent; }
    QFrame#spotRow:hover, QFrame#spotRow[sel="true"] { background: %(panel2)s; }
    QPushButton#setNavBtn { border: 1px solid transparent; border-radius: 8px; background: transparent; padding: 8px 12px;
                            font-size: 14px; color: %(muted)s; text-align: left; }
    QPushButton#setNavBtn:hover { color: %(text)s; }
    QPushButton#setNavBtn:checked { background: transparent; color: %(text)s; }
    QFrame#slidePill { background: %(panel2)s; border: none; border-radius: 8px; }
    QPushButton#setNavBtn:focus:!checked { border-color: %(border2)s; }
    QFrame#setNav { background: transparent; border: none; }
    QFrame#setCard { background: transparent; border: none; }
    QFrame#setRow { background: transparent; border: none; border-top: 1px solid %(border)s; border-radius: 0; }
    QLabel#setTitle { font-size: 14px; font-weight: 500; }
    QLabel#setDesc { color: %(muted)s; font-size: 13px; }
    QLabel#setH1 { font-size: 16px; font-weight: 500; }
    QFrame#playPill { background: %(panel2)s; border: 1px solid %(border2)s; border-radius: 16px; }
    QLabel#setGroup { font-size: 13px; font-weight: 600; color: %(muted)s; }
    QLabel#dlgError { color: %(bad)s; font-size: 13px; }
    QMessageBox QLabel#qt_msgbox_label { font-size: 14px; font-weight: 500; }
    QMessageBox QDialogButtonBox { min-width: 370px; }
    QMessageBox QLabel#qt_msgbox_informativelabel { font-size: 13px; color: %(muted)s; }
    QLabel[tone="ok"] { color: %(ok)s; }
    QLabel[tone="bad"] { color: %(bad)s; }
    QLabel[tone="warn"] { color: %(warn)s; }
    QLabel[tone="accent"] { color: %(accent)s; }
    QLabel[tone="muted"] { color: %(muted)s; }
    QLabel#emptyIcon { font-size: 56px; }
    QFrame#loginState { background: %(panel2)s; border: none; border-radius: 12px; }
    QLabel#loginIcon { background: %(panel3)s; border-radius: 20px; }
    QProgressBar#loginBar { background: %(panel3)s; height: 4px; min-height: 4px; max-height: 4px; border-radius: 0; }
    QProgressBar#loginBar::chunk { border-radius: 0; }
    QLabel#wizDot { border-radius: 4px; background: %(wait)s; }
    QLabel#wizDot[on="true"] { background: %(accent)s; }
    QLabel#steamLogo { background: #171A21; color: #C7D5E0; border-radius: 12px; padding: 10px 16px; font-weight: 600; }
    QLabel#wizQr { background: #FFFFFF; color: #141414; border-radius: 12px; }
    QLabel#wizStep[tone="accent"], QLabel#wizQrState[tone="ok"], QLabel#wizOk { font-weight: 600; }
    QLabel#wizOk { color: %(ok)s; font-size: 14px; }
    QPushButton#wizPwMode { color: %(accent)s; text-align: right; border: none; padding: 2px; background: transparent; }
    QLineEdit#setFind { border-radius: 12px; padding: 7px 10px; }
    QFrame#qRow { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 12px; }
    QFrame#qRow[tone="bad"] { border-color: %(bad)s; }
    QFrame#qRow[tone="ai"] { border-color: %(accent)s; }
    QLabel#qText { font-size: 13px; }
    QLabel#qOk { color: %(ok)s; font-size: 13px; padding: 2px 4px; }
    QLabel#glassTitle { font-size: 16px; font-weight: 600; background: transparent; }
    QLabel#glassH { font-size: 13px; font-weight: 600; color: %(muted)s; background: transparent; padding-top: 4px; }
    QPushButton#viewOpt { background: transparent; border: 1px solid transparent; border-radius: 12px; padding: 0 10px;
        min-height: 40px; font-size: 14px; text-align: left; color: %(text)s; }
    QPushButton#viewOpt:hover { background: %(panel2)s; }
    QPushButton#acctRow { background: transparent; border: 1px solid transparent; border-radius: 12px; padding: 0; }
    QPushButton#acctRow:hover { background: %(panel2)s; }
    QPushButton#acctRow:focus { border-color: %(border2)s; }
    QPushButton#viewOpt:focus { border-color: %(border2)s; }
    QPushButton#viewOpt:checked { background: %(panel3)s; font-weight: 600; }
    QPushButton#colHead { background: transparent; border: none; padding: 0; text-align: left; font-size: 12px; color: %(muted)s; }
    QPushButton#colHead:hover, QPushButton#colHead:focus, QPushButton#colHead[on="true"] { color: %(text)s; }
    QPushButton#colHead[on="true"] { font-weight: 600; }
    QSlider#sizeSlider { min-height: 28px; background: transparent; }
    QSlider#sizeSlider::groove:horizontal { height: 6px; border-radius: 3px; background: %(border2)s; }
    QSlider#sizeSlider::add-page:horizontal { height: 6px; border-radius: 3px; background: %(accent)s; }
    QSlider#sizeSlider::handle:horizontal { width: 16px; height: 16px; margin: -5px 0; border-radius: 8px; background: %(text)s; }
    QSlider#sizeSlider::handle:horizontal:focus { background: %(accent)s; }
    QPushButton#pillBtn[active="true"] { border-color: %(accent)s; color: %(accent)s; }
    QPushButton#fChip { background: rgba(255,255,255,0.06); border: 1px solid %(border2)s; border-radius: 12px;
        padding: 5px 14px; font-size: 12px; min-height: 20px; }
    QPushButton#tagPill { background: %(panel2)s; border: 1px solid transparent; border-radius: 12px; padding: 4px 11px;
        font-size: 12px; color: %(muted)s; }
    QPushButton#tagPill:hover, QPushButton#tagPill:focus { color: %(text)s; border-color: %(border2)s; }
    QPushButton#fChip:hover { border-color: %(muted)s; }
    QPushButton#fChip:checked { background: %(accent)s; color: %(on_accent)s; border-color: %(accent)s; font-weight: 600; }
    QLabel#emptyIcon { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 32px; }
    QLabel#emptyIcon[small="true"] { border-radius: 22px; }
    QLabel#emptyTitle { font-size: 16px; font-weight: 500; background: transparent; }
    QFrame#emptyState { background: transparent; }
    QFrame#dangerCard QLabel { background: transparent; }
    QFrame#dangerCard QLabel#setTitle { color: %(bad)s; }
    QPushButton#dangerBtn { background: transparent; color: %(bad)s; border: 1px solid %(bad)s; border-radius: 16px;
        padding: 6px 16px; font-weight: 600; min-height: 20px; }
    QPushButton#dangerBtn:hover { background: %(bad)s; color: #FFFFFF; }
    QCheckBox { spacing: 12px; background: transparent; }
    QCheckBox[bare="true"] { spacing: 0px; }
    QCheckBox::indicator { width: 38px; height: 22px; border: none; background: transparent;
        image: url(%(tog_off)s); }
    QCheckBox::indicator:checked { image: url(%(tog_on)s); }
    QLabel#setH2 { font-size: 16px; font-weight: 500; }
    QLabel#storTotal { font-size: 26px; font-weight: 300; }
    QFrame#storCard { background: %(panel2)s; border: 1px solid %(border)s; border-radius: 16px; }
    QFrame#dangerCard { background: transparent; border: none; }
    QLabel#verLbl { color: %(muted)s; font-size: 12px; }
    QComboBox#pillCombo { background: %(panel)s; border: 1px solid %(border)s; border-radius: 12px;
                          padding: 0 14px; font-size: 14px; min-height: 40px; }
    QComboBox#pillCombo:hover { border-color: %(muted)s; }
    QComboBox::drop-down { border: none; width: 26px; }
    QComboBox::down-arrow { image: url(%(chev)s); width: 11px; height: 11px; }
    QLineEdit#searchBox { background: %(panel)s; border: 1px solid %(border)s; border-radius: 12px;
                          padding: 0 10px; font-size: 14px; min-height: 40px; }
    QLineEdit#searchBox:focus { border-color: %(accent)s; }
    QFrame#vsep { background: %(border2)s; border: none; }
    QFrame#gcard { background: transparent; border: none; }
    QLabel#cardName { font-size: 14px; font-weight: 500; }
    QLabel#cardState, QLabel#cardSource { font-size: 12px; color: %(faint)s; }
    QLabel#cardState[tone="ok"] { color: %(ok)s; }
    QLabel#cardState[tone="accent"] { color: %(accent)s; }
    QLabel#cardState[tone="muted"] { color: %(muted)s; }
    QLabel#cardState[tone="bad"] { color: %(bad)s; }
    QLabel#gameName { font-size: 26px; font-weight: 600; }
    QLabel#gameName[long="1"] { font-size: 20px; }
    QLabel#gameName[long="2"] { font-size: 26px; }
    QLabel#gpState, QLabel#gpVal { font-size: 14px; }
    QLabel#gpCount, QLabel#gpKey { font-size: 14px; color: %(muted)s; }
    QPushButton#playBig { background: %(accent)s; color: %(on_accent)s; border: 1px solid %(accent)s; border-radius: 12px;
                          min-height: 52px; padding: 0 20px; font-size: 16px; font-weight: 600; }
    QPushButton#playBig:hover { background: %(accent2)s; border-color: %(accent2)s; }
    QPushButton#playBig:focus { border-color: %(muted)s; }
    QPushButton#playBig:disabled { background: %(panel3)s; color: %(muted)s; border-color: %(panel3)s; }
    QPushButton#quiet, QPushButton#goldLink { background: transparent; border: 1px solid transparent; border-radius: 8px;
                                              color: %(muted)s; padding: 4px 0; font-size: 13px; }
    QPushButton#heroBtn { background: rgba(28, 29, 31, 0.72); color: #EBEBEB; border: 1px solid rgba(235, 235, 235, 0.24);
        border-radius: 12px; padding: 0 16px; font-size: 14px; }
    QPushButton#heroBtn:hover, QPushButton#heroBtn:focus { border-color: #EBEBEB; }
    QPushButton#quiet:hover { color: %(text)s; }
    QPushButton#goldLink { color: %(accent)s; font-size: 14px; }
    QPushButton#goldLink:hover { color: %(accent2)s; }
    QPushButton#quiet:focus, QPushButton#goldLink:focus { border-color: %(border2)s; }
    QFrame#sampleCard { background: %(panel)s; border: none; border-radius: 16px; }
    QFrame#sampleHalf0 { background: transparent; border: none; }
    QFrame#sampleHalf1 { background: transparent; border: none; border-right: 1px solid %(border)s; }
    QLabel#sampleCap { font-size: 12px; color: %(faint)s; }
    QLabel#sampleAr { font-size: 20px; }
    QLabel#sampleSrc { font-size: 16px; color: %(muted)s; }
    QPushButton#thumbTile { background: %(panel2)s; border: none; border-radius: 8px; color: %(muted)s;
                            padding: 0 4px; font-size: 12px; }
    QPushButton#thumbTile:hover { background: %(panel3)s; color: %(text)s; }
    QLabel#pageH1 { font-size: 20px; font-weight: 600; }
    QLabel#pageSub { font-size: 14px; color: %(muted)s; }
    QLabel#acctName { font-size: 16px; font-weight: 500; }
    QLabel#acctSub { font-size: 13px; color: %(muted)s; }
    QLabel#acctSub[tone="ok"] { color: %(ok)s; }
    QLabel#acctSub[tone="accent"] { color: %(accent)s; }
    QFrame#platformCard { background: %(panel)s; border: 1px solid %(border)s; border-radius: 16px; }
    QPushButton#cardIcon { border: none; padding: 6px; border-radius: 8px; }
    QPushButton#cardSid { border: none; padding: 0; min-width: 0; text-align: right; color: %(muted)s; font-size: 12px; }
    QPushButton#cardSid:hover, QPushButton#cardSid:focus { color: %(text)s; background: transparent; }
    QPushButton#cardRow { background: %(panel2)s; border: 1px solid transparent; min-height: 40px; padding: 0 12px; text-align: left; }
    QPushButton#cardRow:hover, QPushButton#cardRow:focus { border-color: %(border2)s; }
    QPushButton#cardState { background: transparent; border: 1px solid %(border2)s; border-radius: 12px; padding: 3px 10px;
                            min-height: 20px; font-size: 12px; color: %(text)s; }
    QPushButton#cardState:hover, QPushButton#cardState:focus { background: %(panel2)s; border-color: %(muted)s; }
    QLabel#cardPill { border: 1px solid %(border2)s; border-radius: 12px; padding: 3px 8px; min-height: 18px; font-size: 12px; }
    QLabel#cardPill[tone="warn"], QLabel#acctSub[tone="warn"] { color: %(warn)s; }
    QLabel#platformName { font-size: 16px; font-weight: 600; }
    QLabel#cardCount { background: %(panel3)s; border-radius: 8px; padding: 3px 9px; font-size: 13px; font-weight: 600; }
    QFrame#cardStats { background: %(panel2)s; border-radius: 12px; }
    QLabel#cardNum { font-size: 16px; font-weight: 600; }
    QLabel#cardNumKey { font-size: 12px; color: %(muted)s; }
    QFrame#readyCard { background: %(panel)s; border: none; border-radius: 16px; }
    QLabel#readyName { font-size: 16px; font-weight: 500; }
    QListWidget#storesGrid { background: transparent; border: none; outline: none; }
    QFrame#libTabs { border: none; border-bottom: 1px solid %(border)s; }
    QLabel#vidLbl { background: rgba(0,0,0,0.55); color: #EBEBEB; border-radius: 8px; padding: 3px 10px; font-size: 12px; }
    /* ---- المراجعة والمسرد ---- */
    QTableView#review, QTableView#glossTable { background: transparent; border: none; border-radius: 0; }
    QTableView#review { selection-background-color: transparent; }
    QTableView#review::item:selected { background: transparent; }
    QTableView#glossTable QHeaderView { background: transparent; border: none; }
    QTableView#glossTable QHeaderView::section { background: transparent; border: none; color: %(muted)s;
        font-size: 13px; font-weight: 400; padding: 0 4px; }
    QPlainTextEdit#edSrc { background: transparent; border: none; padding: 0; color: %(muted)s; font-size: 14px; }
    QPlainTextEdit#edTr { background: transparent; border-color: %(border2)s; font-size: 16px; padding: 8px 12px; }
    QPlainTextEdit#edTr:focus { border-color: %(accent)s; }
    /* ---- العمليات ---- */
    QLabel#opsPct { font-size: 56px; font-weight: 300; }
    QFrame#opsRow { background: transparent; border: none; border-top: 1px solid %(border)s; border-radius: 0; }
    QFrame#opsRow0 { background: transparent; border: none; }
    QLabel#stepName { font-size: 16px; }
    QLabel#stepName[state="wait"] { color: %(faint)s; }
    QLabel#stepSub { font-size: 13px; color: %(muted)s; }
    QLabel#recAr { font-size: 14px; }
    QLabel#recEn { font-size: 14px; color: %(muted)s; }
    QLabel#dlThumb { background: %(panel2)s; border-radius: 8px; }
    QLabel#rowName { font-size: 14px; }
    QLabel#rowInfo { font-size: 13px; color: %(muted)s; }
    QLabel#tabCount { font-size: 13px; color: %(faint)s; }
    QToolButton#rowIcon { background: transparent; border: none; border-radius: 8px; }
    QPushButton#rowIcon { background: transparent; border: none; border-radius: 8px; padding: 6px; min-height: 0; }
    QPushButton#rowIcon:hover, QPushButton#rowIcon:focus { background: %(panel2)s; }
    QToolButton#rowIcon:hover, QToolButton#rowIcon:focus { background: %(panel2)s; }
    QPlainTextEdit#opsLog { font-size: 12px; color: %(muted)s; }
    QLabel#notice { background: %(panel3)s; color: %(text)s; border-radius: 12px; padding: 10px 18px; font-size: 13px; }
    QPushButton#railUpdate { background: %(accent)s; color: %(on_accent)s; border: none; border-radius: 12px;
                             min-height: 38px; padding: 0 8px; font-size: 13px; font-weight: 600; }
    QPushButton#railUpdate:hover { background: %(accent2)s; }
    QFrame#seg { background: %(panel)s; border: 1px solid %(border)s; border-radius: 12px; }
    QPushButton#segBtn { background: transparent; border: none; border-radius: 8px; color: %(muted)s;
                         min-height: 34px; padding: 0 14px; font-size: 14px; }
    QPushButton#segBtn:hover { color: %(text)s; }
    QPushButton#segBtn:checked { background: %(panel3)s; color: %(text)s; }
    QPushButton#kbd { background: transparent; border: 1px solid %(border2)s; border-radius: 4px; color: %(faint)s;
                      padding: 0 6px; font-size: 12px; }
    QFrame#sideHdrLine { background: %(border)s; border: none; }
    QLabel#secTitle { font-size: 16px; font-weight: 500; }
    QLabel#secCount { color: %(muted)s; font-size: 13px; }
    QFrame#hline { background: %(border)s; border: none; }
    QLabel#pageTitle { font-size: 26px; font-weight: 300; }
    QPushButton#arabizeBtn { background: transparent; color: %(text)s; border: 1px solid %(border2)s;
                             border-radius: 12px; padding: 0 20px; font-size: 14px; min-height: 40px; }
    QPushButton#arabizeBtn:hover { background: %(panel2)s; }
    QScrollArea#thumbStrip, QWidget#thumbHolder { background: transparent; border: none; }
    QFrame#bigCard { background: %(panel)s; border: 1px solid %(border)s; border-radius: 16px; }
    QLabel#cardTitle { font-size: 16px; font-weight: 500; }
    QLabel#descText { font-size: 13px; color: %(muted)s; }
    QLabel#chipOut { border: 1px solid %(border2)s; border-radius: 12px; padding: 3px 11px; font-size: 12px; }
    QToolButton#chipBrand { border: 1px solid %(border2)s; border-radius: 12px; padding: 3px 10px; font-size: 12px;
        background: transparent; color: %(text)s; }
    QLabel#infoVal { font-size: 13px; font-weight: 500; }
    """ % c + ("" if sys.platform == "darwin" else """
    QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
    QScrollBar:horizontal { background: transparent; height: 10px; margin: 0; }
    QScrollBar::handle { background: %(border2)s; border-radius: 3px; margin: 2px; }
    QScrollBar::handle:vertical { min-height: 40px; }
    QScrollBar::handle:horizontal { min-width: 40px; }
    QScrollBar::handle:disabled { background: transparent; }
    QScrollBar::handle:hover { background: %(faint)s; }
    QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
    QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
    """ % c)


