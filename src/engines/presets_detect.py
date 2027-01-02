# @arabizer-part indent=0
# =====================================================================
# 7) المشروع: الملفات + ذاكرة الترجمة
# =====================================================================
ENGINE_PRESETS = {
    "unity": ("Unity (XUnity / TextMeshPro / I2)", "reshape_reverse"),
    "rpgmaker": ("RPG Maker MV / MZ", "reshape_reverse_lro"),
    "renpy": ("Ren'Py (مع config.rtl = True)", "none"),
    "godot4": ("Godot 4", "none"),
    "godot3": ("Godot 3", "reshape_reverse"),
    "unreal": ("Unreal Engine", "none"),
    "gamemaker": ("GameMaker / محركات قديمة", "reshape_reverse"),
    "qsp": ("QSP (Quest Soft Player)", "none"),
    "rgss": ("RPG Maker XP / VX / VX Ace", "reshape_reverse"),
    "twine": ("Twine (SugarCube / Harlowe)", "none"),
    "tyrano": ("TyranoScript / TyranoBuilder", "none"),
    "lamb": ("Rolling Crown (HTML / Electron)", "none"),
    "kirikiri": ("Kirikiri / KAG (吉里吉里)", "reshape_reverse"),
    "artemis": ("Artemis Engine (root.pfs)", "reshape_reverse"),
    "wolf": ("WOLF RPG Editor", "reshape_reverse"),
    "libgdx": ("Java / libGDX (حزمة ترجمة)", "reshape_reverse"),
    "construct": ("Construct 2 / 3 (HTML5)", "none"),
    "vnjson": ("قصة HTML (vn-project / JSON)", "none"),
    "love": ("LÖVE / Love2D (Lua)", "reshape_reverse"),
    "rm2k": ("RPG Maker 2000 / 2003 (EasyRPG)", "reshape_reverse"),
    "system4": ("AliceSoft System 4", "none"),
    "electron": ("Electron (HTML/JS)", "none"),
    "pgmmv": ("Pixel Game Maker MV", "reshape_reverse"),
    "choicescript": ("ChoiceScript (قصص الخيارات)", "none"),
    "inkweb": ("ink / Inky (قصة ويب)", "none"),  # المعالجة داخل System4Handler (تشكيل + عكس + رموز الخط)
    "custom": ("مخصص", None),
}

RENPY_SETUP = """# ملف أضافه معرّب الألعاب: ضعه داخل مجلد game/
# يفعّل اتجاه اليمين لليسار وتشكيل الحروف المدمج في Ren'Py
init python:
    config.rtl = True

# ضع خطاً عربياً (مثل Cairo أو Noto Sans Arabic) داخل game/fonts/ ثم أزل علامة # من الأسطر التالية:
# define gui.text_font = "fonts/NotoSansArabic-Regular.ttf"
# define gui.name_text_font = "fonts/NotoSansArabic-Regular.ttf"
# define gui.interface_text_font = "fonts/NotoSansArabic-Regular.ttf"
"""


# صندوق اسم المتحدث في الرسالة: \N<ミユキ> (Lunatlazur_ActorNameWindow) و\n<Bob> (Yanfly). الاسم بداخله يُترجم وحده
# ويُكتب بالعربية عند التطبيق؛ بقي بلغته الأصلية لأن حماية الرموز تبقيه كما هو (تقرير Miyuki-san: «ケンイチ»)
_RPGM_NAMEBOX = re.compile(r"(\\[Nn][CcRrLl]?<(?:\\[A-Za-z]+(?:\[[^\]\n]*\]|(?=\\))|\\[{}])*)([^<>\n\\]{1,40})(>)")
_RPGM_SPEAKER = re.compile(r"^(\s*(?:<WordWrap>\s*)?)\[([^\[\]\n]{1,60})\](:\s*)", re.I)


def rpgm_speaker_tag(data_file, _seen={}):  # noqa: B006 — ذاكرة لكل مجلد
    """لعبة RPG Maker فيها إضافة تأخذ اسم المتحدث من أول الرسالة «[الاسم]: النص» (Demonheart: Hunters)؟"""
    d = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(data_file))), "js", "plugins")
    if d not in _seen:
        _seen[d] = False
        try:
            for n in os.listdir(d):
                if n.lower().endswith(".js") and not n.startswith("Arabizer"):
                    with open(os.path.join(d, n), encoding="utf-8", errors="replace") as f:
                        if r"/\[(.*?)\]:" in f.read():
                            _seen[d] = True
                            break
        except OSError:
            pass
    return _seen[d]


class Project:
    def __init__(self):
        self.files = []  # [{"path","root","handler","entries":[(id, src)]}]
        self.memory = {}  # source -> translation (منطقي، قبل المعالجة)

    def add(self, inputs, log=print):
        for path, root in collect_files(inputs):
            if any(f["path"] == path for f in self.files):
                continue
            h = handler_for(path)
            if not h:
                continue
            try:
                entries = h.extract(path)
            except Exception as e:  # noqa
                log("تخطي %s: %s" % (path, e))
                continue
            if entries:
                self.files.append({"path": path, "root": root, "handler": h, "entries": entries})
                log("%s  ←  %d نص  [%s]" % (path, len(entries), h.name))

    def sources(self):
        seen, out, names = set(), [], []
        for f in self.files:
            rpgm = isinstance(f.get("handler"), RpgMakerHandler)
            for _, s in f["entries"]:
                if s not in seen:
                    seen.add(s)
                    out.append(s)
                    if rpgm and "<" in s:
                        names += [m.group(2) for m in _RPGM_NAMEBOX.finditer(s)]
        for n in names:  # أسماء صناديق المتحدث تُترجم كنصوص مستقلة
            if n.strip() and n not in seen and not has_arabic(n):
                seen.add(n)
                out.append(n)
        return out

    def _namebox_ar(self, text, mode, strip_harakat):
        def rep(m):
            t = box_name(m.group(2).strip(), self.memory.get(m.group(2)))
            if not t or not has_arabic(t) or TOKEN_RE.search(t):
                return m.group(0)
            t = re.sub(r"[<>\n\\]", "", t).strip()
            return m.group(1) + arabize(t, mode, 0, strip_harakat) + m.group(3)
        return _RPGM_NAMEBOX.sub(rep, text)

    def missing(self):
        # ترجمة لا تحتوي أي حرف عربي (نُسخت كما هي) تُعدّ غير مترجمة، فتُترجم من جديد
        src = self.sources()
        root = next((f.get("root") for f in self.files if f.get("root")), None)
        mine = manual_load(root) if root else {}
        redo = set(s for s in label_redo(self.memory, src) if s not in mine)  # عنوان بترجمة محفوظة لا تصلح له
        return [s for s in src
                if not self.memory.get(s) or ((not has_arabic(self.memory[s]) or marks_only(self.memory[s]) and s not in mine) and _has_words(s)
                                              and known_ui(s) != self.memory[s])  # MP يبقى MP عمداً
                or not code_intact(s, self.memory[s])  # ترجمة غيّرت الكود: تُعاد
                or english_as_name(s, self.memory[s])  # You ← «يو»: تُعاد
                or s in redo]

    def save_memory(self, path):
        _write_text(path, json.dumps({"app": "GameArabizer", "version": VERSION, "memory": self.memory},
                                     ensure_ascii=False, indent=1))

    def load_memory(self, path):
        txt, _ = _read_text(path)
        d = json.loads(txt)
        self.memory.update(s4_clean_memory(d.get("memory", d)))

    def export_csv(self, path):
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["original", "arabic"])
        for s in self.sources():
            w.writerow([s, self.memory.get(s, "")])
        _write_text(path, buf.getvalue(), bom=True)  # BOM ليفتح بالعربية في Excel

    def import_csv(self, path):
        txt, _ = _read_text(path)
        n = 0
        for i, row in enumerate(csv.reader(io.StringIO(txt))):
            if i == 0 and row[:1] == ["original"]:
                continue
            if len(row) >= 2 and row[1].strip():
                self.memory[row[0]] = row[1]
                n += 1
        return n

    def export(self, out_dir, mode, wrap=0, strip_harakat=False, keep_untranslated=True, log=print):
        written = 0
        has_rpy = False
        for f in self.files:
            if not f.get("handler"):  # نصوص ظهرت أثناء اللعب (wolf_live_add): ليست في ملف يُكتب
                continue
            if f.get("out"):
                out_path = f["out"]
            else:
                rel = os.path.relpath(f["path"], f["root"])
                if f["handler"].out_ext:
                    rel = os.path.splitext(rel)[0] + f["handler"].out_ext
                out_path = os.path.join(out_dir, rel)
            tr = {}
            tagged = isinstance(f["handler"], RpgMakerHandler) and rpgm_speaker_tag(f["path"])
            one_line = getattr(f["handler"], "one_line", ())  # خيار أو اسم: سطر واحد مهما طال
            rows = isinstance(f["handler"], RpgMakerHandler)
            for eid, src in f["entries"]:
                room = row_wrap(src, wrap, eid in getattr(f["handler"], "_joined", ())) if rows else wrap
                t = self.memory.get(src)
                if t and not code_intact(src, t):
                    t = None  # الترجمة غيّرت جزءاً من الكود: نترك النص الأصلي حتى لا تتعطل اللعبة
                if t:
                    m = _RPGM_SPEAKER.match(t) if tagged and _RPGM_SPEAKER.match(src) else None
                    if m:  # الاسم يبقى أول الرسالة بأقواسه لتأخذه الإضافة، والعكس للنص وحده
                        tr[eid] = "%s[%s]%s%s" % (m.group(1), arabize(m.group(2), mode, 0, strip_harakat), m.group(3),
                                                  arabize(t[m.end():], mode, room, strip_harakat))
                    else:
                        tr[eid] = arabize(t, mode, 0 if eid in one_line else room, strip_harakat)
                    if rows and "<" in tr[eid]:
                        tr[eid] = self._namebox_ar(tr[eid], mode, strip_harakat)
            if not tr and not keep_untranslated:
                continue
            try:
                f["handler"].write(f["path"], out_path, tr)
                written += 1
                has_rpy = has_rpy or f["path"].lower().endswith(".rpy")
                log("✔ %s  (%d/%d مترجم)" % (out_path, len(tr), len(f["entries"])))
            except Exception as e:  # noqa
                log("✘ %s: %s" % (f["path"], e))
        if has_rpy and out_dir:
            _write_text(os.path.join(out_dir, "arabic_rtl_setup.rpy"), RENPY_SETUP)
        return written

    def in_place(self):
        files = [f for f in self.files if f.get("handler")]
        return bool(files) and all(f.get("out") for f in files)


# =====================================================================
# 7b) التعريب بضغطة واحدة: كشف المحرك + التطبيق على اللعبة مع نسخة احتياطية
# =====================================================================
BACKUP_DIR = "_arabizer_backup"


def _walk_files(base, exts, skip=(), limit=3000):
    out = []
    for root, dirs, names in os.walk(base):
        dirs[:] = [d for d in dirs if d not in skip and d != BACKUP_DIR and not d.startswith(".")]
        for n in names:
            if os.path.splitext(n)[1].lower() in exts:
                out.append(os.path.join(root, n))
                if len(out) >= limit:
                    return out
    return sorted(out)


def detect_game(folder):
    """يعيد dict: engine, label, root, files, note"""
    f = os.path.abspath(folder)
    # مجلد Data للعبة WOLF (ستيم دك: Sister Travel أُضيفت بمسار …/Sister Travel/Data): اللعبة هي المجلد الأب
    if os.path.basename(f).lower() == "data" and os.path.isfile(os.path.join(os.path.dirname(f), "Game.exe")) and (
            glob.glob(os.path.join(glob.escape(f), "*.wolf")) or os.path.isdir(os.path.join(f, "BasicData"))):
        wolf_fix_misrooted(f)
        f = os.path.dirname(f)
    if f.endswith("_Data") or (f.endswith(".app") and not find_renpy_game_dir(f)):
        f = os.path.dirname(f)
    j = lambda *p: os.path.join(f, *p)  # noqa
    names = os.listdir(f) if os.path.isdir(f) else []

    def res(engine, files, note="", root=f):
        return {"engine": engine, "label": ENGINE_PRESETS[engine][0], "root": root, "files": files, "note": note}

    # --- Ren'Py (يشمل تطبيقات ماك .app) ---
    gdir = find_renpy_game_dir(f)
    if gdir:
        root = f
        if os.path.abspath(gdir) == f:  # اختار المستخدم مجلد game نفسه
            root = os.path.dirname(f)
            if os.path.basename(root) == "autorun":  # داخل تطبيق ماك
                root = os.path.dirname(os.path.dirname(os.path.dirname(root)))
        return dict(res("renpy", [], "", root=root), game_dir=gdir)
    # --- RPG Maker MV / MZ ---
    # قد توجد أكثر من نسخة من البيانات (نسخة ويندوز في www ونسخة داخل تطبيق الماك): نعرّبها كلها
    cands = [j("www", "data"), j("data"), f, j("Contents", "Resources", "app.nw", "www", "data"),
             j("Contents", "Resources", "app.nw", "data")]
    for n in names:
        if n.endswith(".app"):
            cands += [j(n, "Contents", "Resources", "app.nw", "www", "data"), j(n, "Contents", "Resources", "app.nw", "data")]
    found = []
    for d in cands:
        if os.path.isfile(os.path.join(d, "System.json")) and os.path.abspath(d) not in [os.path.abspath(x) for x in found]:
            found.append(d)
    if found:
        files = []
        for d in found:
            files += [os.path.join(d, n) for n in sorted(os.listdir(d)) if RPGM_FILES.match(n)]
        r = res("rpgmaker", files)
        r["data_dir"] = found[0]
        r["data_dirs"] = found
        return r
    # --- RPG Maker XP / VX / VX Ace ---
    r = detect_rgss(f, names)
    if r:
        return r
    # --- RPG Maker 2000 / 2003 ---
    r = detect_rm2k(f, names)
    if r:
        return r
    # --- TyranoScript ---
    r = detect_tyrano(f, names)
    if r:
        return r
    # --- Rolling Crown (Demonheart) ---
    r = detect_lamb(f, names)
    if r:
        return r
    # --- WOLF RPG Editor 3.x (بيانات مفكوكة UTF-8) ---
    if any(n.lower().endswith(".wolf") for n in names) or os.path.isfile(j("Data", "BasicData", "Game.dat")) \
            or os.path.isfile(j("Data", "BasicData.wolf")) \
            or os.path.isfile(j("Data", "BasicData", "CommonEvent.dat")):
        wf, why = wolf_files(f)
        return res("wolf", wf or [], why)
    # --- Kirikiri / KAG ---
    r = detect_kirikiri(f, names)
    if r:
        return r
    # --- Artemis Engine (root.pfs) ---
    r = detect_artemis(f, names)
    if r:
        return r
    # --- AliceSoft System 4 (Dohna Dohna، Rance X …) ---
    r = detect_system4(f, names)
    if r:
        return r
    # --- قصة HTML بملفات JSON (vn-project) ---
    r = detect_vnjson(f, names)
    if r:
        return r
    # --- ChoiceScript (Choice of Games / Hosted Games) و ink بنسخة الويب ---
    r = detect_choicescript(f, names) or detect_inkweb(f, names)
    if r:
        return r
    # --- Construct 2 / 3 ---
    r = detect_construct(f, names)
    if r:
        return r
    # --- Pixel Game Maker MV (Resources/data/project.json) ---
    r = detect_pgmmv(f, names)
    if r:
        return r
    # --- LÖVE (Love2D) ---
    r = detect_love(f, names)
    if r:
        return r
    # --- GameMaker (data.win / game.unx / game.ios) ---
    r = detect_gamemaker(f, names)
    if r:
        return r
    # --- Twine (ملف HTML واحد) ---
    htmls = [j(n) for n in names if n.lower().endswith((".html", ".htm")) and os.path.isfile(j(n))]
    tw = [h for h in htmls if is_twine_html(h)]
    if tw:
        return res("twine", tw)
    # --- Unity ---
    is_unity = (os.path.isfile(j("UnityPlayer.dll")) or any(n.endswith("_Data") and os.path.isdir(j(n)) for n in names)
                or os.path.isdir(j("Contents", "Resources", "Data")) or os.path.isdir(j("BepInEx"))
                or any(n.endswith(".app") and (os.path.isfile(j(n, "Contents", "Frameworks", "UnityPlayer.dylib"))
                                               or os.path.isfile(j(n, "Contents", "Resources", "Data", "globalgamemanagers"))
                                               or os.path.isdir(j(n, "Contents", "Resources", "Data", "Managed")))
                       for n in names))  # Unity قبل 2019 على الماك بلا UnityPlayer.dylib (تقرير Love Esquire)
    if is_unity:
        tdir = j("BepInEx", "Translation")
        files = _walk_files(tdir, {".txt"}) if os.path.isdir(tdir) else []
        files = [p for p in files if os.path.basename(os.path.dirname(p)).lower() in ("text", "translation") or "Text" in p]
        return res("unity", files, "")
    # --- Godot ---
    if os.path.isfile(j("project.godot")):
        return res("godot4", _walk_files(f, {".csv", ".po", ".pot"}, skip=(".godot", ".import", "addons")))
    r = detect_godot_pck(f, names) if not is_unity else None
    if r:
        return r
    # --- Unreal ---
    if any(n.endswith(".uproject") for n in names) or os.path.isdir(j("Engine")):
        loc = _walk_files(f, {".po"})
        if loc:
            return res("unreal", loc, "")
        r = detect_unreal_pak(f, names)
        if r:
            return r
        return res("unreal", [], "لعبة Unreal: لم أجد أرشيفات ‎.pak‎ فيها نصوص قابلة للتعريب.")
    # --- Java / libGDX بنظام حزم الترجمة (Tales of Androgyny): ملف ‎.jar‎ في المجلد أو مجلد داخله ---
    r = detect_java_tr(f)
    if r:
        return r
    # --- QSP (يشمل ألعاب Quest Navigator: assets/standalone_content/start.qsp) ---
    qsps = qsp_files(f)
    if qsps:
        main = qsp_main_file(qsps)
        # جذر اللعبة: المجلد الذي فيه ملفها (فوق assets/standalone_content في ألعاب Quest Navigator)
        groot = os.path.dirname(main)
        for skip in ("standalone_content", "assets"):
            if os.path.basename(groot).lower() == skip:
                groot = os.path.dirname(groot)
        if os.path.abspath(groot) != f and os.path.abspath(groot).startswith(f + os.sep):
            qsps = [q for q in qsps if q.startswith(os.path.abspath(groot) + os.sep)]
        else:
            groot = f
        r = res("qsp", qsps, root=os.path.abspath(groot))
        r["qsp_main"] = main
        return r
    # --- Electron (HTML/JS بمشغّل Chromium): تعمل على الماك بلا Wine؛ نصوص المشاهد داخل js/*.js ---
    ed = electron_dir(f)
    if ed:
        ep = electron_plan(f)
        app = ep[0] if ep else os.path.join(ed, "resources", "app")
        files = electron_text_files(app) if os.path.isdir(app) else []
        cc_ = is_cocos_game(ed) or is_cocos_game(f)
        if cc_:  # Cocos Creator (تقرير Village Rhapsody): النصوص في assets/*/import/*.json
            files = cocos_text_files(cc_)
        css = [c for c in (os.path.join(ed, "assets", "standalone_content", "UI", "game.css"),) if os.path.isfile(c)]
        note = ""
        if not files and electron_has_arabic(app):
            note = ("هذه اللعبة فيها اللغة العربية أصلاً، ولا تحتاج تعريباً: شغّلها واختر العربية من إعدادات اللغة "
                    "داخلها (Language / Settings).")
        elif not files:
            note = ("لعبة Electron: تعمل على جهازك بدون Wine، لكن لم أجد ملفات مشاهدها (resources/app/js).\n"
                    "استخدم «ترجمة الشاشة» من صفحة اللعبة.")
        r = res("electron", files + css, note)
        r["electron_css"] = css
        return r
    # --- اللعبة في مجلد فرعي وحيد (فُك الأرشيف داخل المجلد: «Futa Concoction/Futa Concoction/...») ---
    sub = game_subdir(f)
    if sub and not sub.endswith(".app"):  # ‎.app‎ يعيد detect_game لمجلده الأب: كانت حلقة لا تنتهي (Love Esquire)
        r = detect_game(sub)
        if r.get("engine") != "custom":
            return r
    if is_renpy_web(f):  # تقرير MILFs In Your Area: نسخة الويب من Ren'Py — تُعرّب داخل game.zip
        gd = renpy_web_prepare(f)
        if gd and _is_renpy_game_dir(gd):
            return dict(res("renpy", [], ""), game_dir=gd, renpy_web=True)
        return res("custom", [], "هذه نسخة الويب من لعبة Ren'Py، وتعذر فتح game.zip فيها.\n"
                                 "نزّل نسخة الكمبيوتر (PC/Mac) من صفحة اللعبة إن وُجدت، أو استخدم «ترجمة الشاشة».")
    # --- غير معروف: لا نعدّل شيئاً تلقائياً (حماية ملفات اللعبة) ---
    arcs = game_dir_archives(f)
    if arcs and arcs[0].lower().endswith(".exe"):  # تقرير My 4 Housemates: مثبّت اللعبة فقط
        return res("custom", [], "هذا المجلد فيه مثبّت اللعبة فقط (%s)، واللعبة لم تُستخرج منه بعد.\n"
                                 "اضغط «فك الضغط هنا» في صفحة اللعبة: تُستخرج اللعبة منه بلا تشغيل المثبّت، "
                                 "ثم تُفحص من جديد." % os.path.basename(arcs[0]))
    if arcs:  # تقرير Futa Concoction: المجلد فيه ملف rar فقط (اللعبة لم تُفك بعد)
        return res("custom", [], "هذا المجلد فيه ملف مضغوط فقط (%s)، واللعبة لم تُفك منه بعد.\n"
                                 "فكّه أولاً (انقر عليه مرتين في Finder، أو بـ The Unarchiver لملفات rar)، "
                                 "ثم أعد فحص اللعبة." % os.path.basename(arcs[0]))
    if unity_webgl_dir(f):  # تقرير Amelia HoneySun: «لا تتعرّب، وش السالفة» — الجواب الصريح بدل «محرك غير معروف»
        return res("custom", [], "لعبة Unity بنسخة المتصفح: تعمل من زر «تشغيل»، لكن نصوصها محزومة داخل ملف "
                                 "Build/‎….data‎ بصيغة لا أعرّبها بعد، فلم أعدّل أي ملف.\n"
                                 "للعب بالعربية الآن: «ترجمة الشاشة» من صفحة اللعبة.")
    return res("custom", [], "لم أتعرف على محرك هذه اللعبة، لذلك لم أعدّل أي ملف حفاظاً عليها.\n"
                         "تأكد أنك اخترت مجلد اللعبة الرئيسي (أو ملف ‎.app‎ على Mac).\n"
                         "ويمكنك تعريب ملفات نصوص محددة يدوياً من «إعدادات متقدمة ← فتح ملفات يدوياً».")


_SIDE_FILES = re.compile(r"(?i)\.(txt|md|pdf|rtf|url|webloc|nfo|ini|zip|rar|7z|tar\.gz|tgz|tar\.xz|jpg|png|ico)$|"
                         r"\.7z\.\d+$|\.part\d+\.rar$")


def game_subdir(f):
    """المجلد الفرعي الوحيد الذي فيه اللعبة، حين لا يكون بجانبه إلا ملفات تعليمات أو أرشيفات أو صور
    (تقرير Futa Concoction: فُك الـ rar فصار فيه «Futa Concoction/» مع SaveInstructions.txt والأرشيف)."""
    try:
        names = [n for n in os.listdir(f) if not n.startswith(".") and n not in (BACKUP_DIR, "__MACOSX")]
    except OSError:
        return None
    dirs = [n for n in names if os.path.isdir(os.path.join(f, n))]
    side_dirs = [n for n in dirs if n.lower() in ("save", "saves", "savedata", "screenshots")]  # مجلد حفظ بجانب اللعبة
    dirs = [n for n in dirs if n not in side_dirs]
    if len(dirs) != 1 or any(not _SIDE_FILES.search(n) for n in names if n not in dirs and n not in side_dirs):
        return None
    return os.path.join(f, dirs[0])


def game_subdirs(f, depth=3):
    """سلسلة المجلدات الفرعية الوحيدة نزولاً (FutaConcoctionCh5P3Win/Futa Concoction/...)."""
    out = []
    while depth > 0:
        f = game_subdir(f)
        if not f:
            break
        out.append(f)
        depth -= 1
    return out


def game_dir_archives(f):
    """ملفات مضغوطة في مجلد ليس فيه غيرها تقريباً (لا ملفات لعبة): اللعبة لم تُفك بعد."""
    try:
        names = [n for n in os.listdir(f) if not n.startswith(".") and n not in (BACKUP_DIR, "__MACOSX")]
    except OSError:
        return []
    arcs = [os.path.join(f, n) for n in names if re.search(r"(?i)\.(zip|rar|7z|tar\.gz|tgz|tar\.xz)$|\.7z\.0*1$", n)
            and os.path.isfile(os.path.join(f, n))]
    if not arcs and len(names) == 1 and os.path.isdir(os.path.join(f, names[0])):
        # تطبيق itch يترك الملف في _download حين لا يفكه (Tales of Androgyny و18+ Futa Quest على ستيم دك)،
        # ومثبّت My 4 Housemates في مجلد فرعي وحيد
        return game_dir_archives(os.path.join(f, names[0]))
    if not arcs:
        return _installer_only(f, names)
    if len(names) - len(arcs) > 2:
        return []
    return sorted(arcs, key=lambda p: -os.path.getsize(p))


def _installer_only(f, names):
    """مجلد كله تقريباً مثبّت NSIS واحد (تقرير My 4 Housemates: ‎Setup 0.1.0.exe‎ بحجم 1.4 GB وبجانبه سجلات بناء
    صغيرة): [مساره]. المثبّت ≥ 90% من حجم المجلد، ولا مجلدات فرعية (لعبة مفكوكة فيها مجلدات)."""
    sizes = {}
    for n in names:
        p = os.path.join(f, n)
        if os.path.isdir(p):
            return []
        try:
            sizes[n] = os.path.getsize(p)
        except OSError:
            pass
    exes = [n for n in sizes if n.lower().endswith(".exe")]
    if not exes:
        return []
    big = max(exes, key=sizes.get)
    if sizes[big] < 0.9 * sum(sizes.values()):
        return []
    try:
        with open(os.path.join(f, big), "rb") as fh:
            head = fh.read(4 << 20)
    except OSError:
        return []
    return [os.path.join(f, big)] if head[:2] == b"MZ" and b"NullsoftInst" in head else []


def detect_rgss(f, names):
    """RPG Maker XP / VX / VX Ace: ملفات Data/*.rxdata|rvdata|rvdata2 أو أرشيف Game.rgss*."""
    arch = next((os.path.join(f, n) for n in RGSS_ARCHIVES if os.path.isfile(os.path.join(f, n))), None)
    ddir = os.path.join(f, "Data")
    try:
        dnames = sorted(os.listdir(ddir)) if os.path.isdir(ddir) else []
    except OSError:
        dnames = []
    loose = [os.path.join(ddir, n) for n in dnames if RGSS_FILES.match(n)]
    if not arch and not loose:
        return None
    if arch and not loose:
        try:
            loose = [os.path.join(f, n) for n, *_ in rgss_list(arch) if RGSS_FILES.match(os.path.basename(n))]
        except Exception:  # noqa
            loose = []
    ext = os.path.splitext(loose[0])[1] if loose else {"Game.rgss3a": ".rvdata2", "Game.rgss2a": ".rvdata"}.get(
        os.path.basename(arch or ""), ".rxdata")
    ver = {".rvdata2": "VX Ace", ".rvdata": "VX", ".rxdata": "XP"}.get(ext, "")
    info = {"engine": "rgss", "label": "RPG Maker " + ver, "root": f, "files": sorted(loose),
            "note": "", "scripts": os.path.join(ddir, "Scripts" + ext), "rgss_ver": ver}
    if arch:
        info["archive"] = arch
        info["files"] = sorted(loose) + [arch]
        info["note"] = "اللعبة محزومة في أرشيف مشفّر؛ سيُفك تلقائياً (يُحفظ الأصل ويُعاد عند إزالة التعريب)."
    return info


