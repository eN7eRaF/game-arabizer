# @arabizer-part indent=0
# ---------------- تقارير المشاكل واكتشاف أخطاء الألعاب ----------------
_UE_TEXT_FILE = re.compile(r"(?i)(\.gxt\d?$|\.locres$|\.ufont$|/text/|/texts?/|localization/|subtitle|dialog|"
                           r"/fonts?/.*\.(uasset|uexp|ttf|otf)$|stringtable|\.csv$|\.json$)")


def _report_ue_paks(z, root, max_files=80, max_total=30 * 1024 * 1024, max_one=8 * 1024 * 1024):
    """ألعاب Unreal: فهرس كل أرشيف ‎.pak‎ + نسخ ملفات النصوص والخطوط الصغيرة منه، لبناء دعم صيغتها
    (مثل GXT في GTA الثلاثية). يفك Oodle بمكتبة اللعبة على ويندوز."""
    paks = []
    for r, ds, fs in os.walk(root):
        ds[:] = [d for d in ds if d not in (BACKUP_DIR, "_arabizer_work") and not d.startswith(".")]
        if os.path.relpath(r, root).count(os.sep) > 6:
            ds[:] = []
        for fn in fs:
            if fn.lower().endswith(".pak"):
                fp = os.path.join(r, fn)
                paks.append((os.path.getsize(fp), fp))
    if not paks:
        return
    total, taken, notes = 0, 0, []
    for _sz, pak in sorted(paks, reverse=True)[:6]:
        rel = os.path.relpath(pak, root)
        try:
            info = pak_open(pak)
        except Exception as ex:  # noqa
            notes.append("%s: %s" % (rel, ex))
            continue
        rows = []
        for name, e in sorted(info["files"].items()):
            cm = info["comp"][e["cm"]] if e["cm"] < len(info["comp"]) else e["cm"]
            rows.append("%s\t%d\t%s%s" % (name, e["usize"], cm or "None", "\tENC" if e["enc"] else ""))
        z.writestr("game/pak/%s.txt" % os.path.basename(pak),
                   "ver=%s mount=%s files=%d comp=%s\n" % (info["ver"], info.get("mount"), len(rows), info["comp"])
                   + "\n".join(rows[:60000]))
        cands = [(n, e) for n, e in info["files"].items() if _UE_TEXT_FILE.search("/" + n) and 0 < e["usize"] <= max_one]
        cands.sort(key=lambda x: (0 if re.search(r"(?i)\.gxt|text/|\.locres|subtitle", x[0]) else 1, x[1]["usize"]))
        for n, e in cands:
            if taken >= max_files or total + e["usize"] > max_total:
                break
            try:
                data = pak_read(pak, info, e)
            except Exception as ex:  # noqa
                notes.append("%s: %s: %s" % (rel, n, ex))
                continue
            z.writestr("game/pak_files/" + re.sub(r"[^\w./-]+", "_", n.lstrip("./")), data)
            total += len(data)
            taken += 1
    z.writestr("game/pak/summary.txt", "paks=%d extracted=%d bytes=%d\n%s" % (len(paks), taken, total,
                                                                            "\n".join(notes[:200])))


def _report_wolf_archives(z, root, max_one=4 * 1024 * 1024):
    """ألعاب WOLF RPG بأرشيفات ‎.wolf‎: أول 256 بايت من كل أرشيف (تحدد نسخة المحرك وصيغة الأرشيف)،
    وأرشيفا النصوص BasicData و MapData كاملين إن كانا صغيرين، وأسماء ملفات مجلد اللعبة فوق Data
    (Game.exe / GamePro.exe: النسخة الاحترافية لها حماية خاصة لا يفكها البرنامج). لبناء فك الأرشيفات العادية."""
    rows = []
    for d in (root, os.path.join(root, "Data")):
        for fp in sorted(glob.glob(os.path.join(glob.escape(d), "*.wolf"))):
            try:
                sz = os.path.getsize(fp)
                with open(fp, "rb") as fh:
                    head = fh.read(256)
                rows.append("%s\t%d\t%s" % (os.path.relpath(fp, root), sz, head.hex()))
                if os.path.basename(fp).lower() in ("basicdata.wolf", "mapdata.wolf") and sz <= max_one:
                    with open(fp, "rb") as fh:
                        z.writestr("game/wolf/" + os.path.basename(fp), fh.read())
            except OSError as ex:
                rows.append("%s\terror\t%s" % (os.path.relpath(fp, root), ex))
    up = os.path.dirname(os.path.abspath(root)) if os.path.basename(os.path.abspath(root)).lower() == "data" \
        else os.path.abspath(root)
    try:
        top = ["%s\t%d" % (n, os.path.getsize(os.path.join(up, n))) for n in sorted(os.listdir(up))
               if os.path.isfile(os.path.join(up, n))][:200]
    except OSError:
        top = []
    z.writestr("game/wolf/headers.txt", "\n".join(rows))
    z.writestr("game/wolf/game_dir.txt", "\n".join(top))


_TEXTY_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]|[A-Za-z]{2,}[ ,.!?'][A-Za-z]")


def _report_cocos(z, base, max_total=60 * 1024 * 1024):
    """ألعاب Cocos Creator: أين النصوص؟ يفك ملفات import/*.json (ومنها المخفية بـ XOR بمفتاح في رأسها)، ويعد النصوص
    المقروءة في كل ملف، ويحفظ عينات منها ومن أكثر الملفات نصاً، ونصوص الكود (main/index.js). لبناء دعم المحرك."""
    rows, samples, total = [], {}, 0
    keys = set()

    def strings(o, path=""):
        if isinstance(o, str):
            if _TEXTY_RE.search(o) and len(o) < 2000 and "\nsize:" not in o:
                yield path, o
        elif isinstance(o, list):
            for i, x in enumerate(o):
                yield from strings(x, "%s[%d]" % (path, i))
        elif isinstance(o, dict):
            for k, x in o.items():
                yield from strings(x, "%s.%s" % (path, k))
    for dp, _dn, fn in os.walk(os.path.join(base, "assets")):
        for n in fn:
            if not n.endswith(".json") or n.startswith("config"):
                continue
            fp = os.path.join(dp, n)
            try:
                sz = os.path.getsize(fp)
                if total + sz > max_total:
                    continue
                total += sz
                with open(fp, "rb") as fh:
                    key, data = cocos_xor_decode(fh.read())
                if key:
                    keys.add(key.decode("ascii", "replace"))
                found = list(strings(json.loads(data.decode("utf-8", "replace"))))
            except Exception as ex:  # noqa
                rows.append((0, os.path.relpath(fp, base), "error: %s" % ex))
                continue
            if found:
                rel = os.path.relpath(fp, base)
                rows.append((len(found), rel, "xor" if key else "plain"))
                samples[rel] = (found, data)
    rows.sort(key=lambda r: -r[0])
    z.writestr("game/cocos/summary.txt", "keys: %s\nfiles with text: %d\n\n" % (sorted(keys), len(samples)) +
               "\n".join("%d\t%s\t%s" % r for r in rows[:400]))
    out = []
    for _c, rel, _k in rows[:25]:
        if rel in samples:
            out.append("== %s" % rel)
            out += ["  %s\t%s" % (p, s[:200].replace("\n", "\\n")) for p, s in samples[rel][0][:60]]
    z.writestr("game/cocos/strings.txt", "\n".join(out))
    for _c, rel, _k in rows[:4]:
        if rel in samples:
            z.writestr("game/cocos/decoded__" + rel.replace("/", "__"), samples[rel][1][:300000])
    lits = []
    for js in glob.glob(os.path.join(glob.escape(base), "assets", "*", "index*.js")) + \
            glob.glob(os.path.join(glob.escape(base), "src", "*.js")):
        try:
            t = open(js, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        hits = [m for m in re.findall(r'"((?:[^"\\\n]|\\.){2,300})"|\'((?:[^\'\\\n]|\\.){2,300})\'', t)
                if _TEXTY_RE.search(m[0] or m[1])]
        lits.append("== %s (%d)" % (os.path.relpath(js, base), len(hits)))
        lits += ["  " + (a or b)[:200] for a, b in hits[:150]]
    z.writestr("game/cocos/js_strings.txt", "\n".join(lits))


def _report_gamemaker(z, info):
    """GameMaker: الكتل وأحجامها، أول بايتات GEN8 وأول سجلات الخطوط وصفحات الصور وTPAG، وعيّنة من نصوص الكود
    (الحقول تختلف بين الإصدارات، وهذه تكفي لمعرفة شكلها في اللعبة بلا ملفها)."""
    p = info.get("gm_data")
    g = GmData(p)
    lines = ["file: %s (%d bytes)" % (os.path.relpath(p, info["root"]), len(g.b)),
             "chunks: " + " ".join("%s:%d" % (n, g.chunks[n][1]) for n in g.order)]
    s, _ = g.chunks.get("GEN8", (0, 0))
    lines.append("GEN8[:64]: " + bytes(g.b[s:s + 64]).hex())
    for name, take in (("FONT", 160), ("TXTR", 48), ("TPAG", 22)):
        for i, (_, ptr) in enumerate(g.plist(name)[:3]):
            lines.append("%s[%d] @%d: %s" % (name, i, ptr, bytes(g.b[ptr:ptr + take]).hex()))
    for i, (_, ptr) in enumerate(g.plist("TXTR")[:3]):
        for k in (1, 2, 3, 6):
            v = g.u32(ptr + 4 * k)
            if 0 < v < len(g.b) - 4:
                lines.append("TXTR[%d] field%d -> %r" % (i, k, bytes(g.b[v:v + 4])))
    code = g.code_strings()
    ents = g.text_entries()
    lines.append("code strings: %d, translatable: %d" % (len(code), len(ents)))
    z.writestr("game/gamemaker/summary.txt", "\n".join(lines))
    z.writestr("game/gamemaker/texts.txt", "\n".join("%s\t%s" % (k, v[:200]) for k, v in ents[:400]))


def _report_pgmmv(z, info):
    """Pixel Game Maker MV: هل فُك project.json؟ شكل fontList (أي الخطوط صور وأيها TTF) وعينة من textList."""
    d = info.get("pgm_data") or ""
    key = pgm_key(d)
    lines = ["data: %s" % os.path.relpath(d, info["root"]), "key: %s" % ("%d bytes" % len(key) if key else "none")]
    with open(os.path.join(d, "project.json"), "rb") as fh:
        raw = fh.read()
    data, enc = pgm_decrypt(raw, key)
    pj = json.loads(data.decode("utf-8-sig"))
    lines.append("encrypted: %s, size: %d, top keys: %s" % (enc, len(raw), sorted(pj)[:80]))
    fl = pj.get("fontList")
    lines.append("\n== fontList (%s)" % type(fl).__name__)
    lines.append(json.dumps(fl, ensure_ascii=False)[:6000])
    texts = list(_pgm_texts(pj.get("textList")))
    lines.append("\n== textList: %d nodes" % len(texts))
    lines += ["  %s\t%s" % (json.dumps(list(p)), json.dumps(t, ensure_ascii=False)[:300]) for p, t in texts[:80]]
    z.writestr("game/pgmmv/summary.txt", "\n".join(lines))


def _renpy_base(root):
    g = find_renpy_game_dir(root) if root else None
    return (g, os.path.dirname(g)) if g else (None, None)


REPORT_KINDS = [  # (المفتاح، النص في القائمة)
    ("no_text", "لا تتعرّب / لم يجد نصوصاً"),
    ("order", "النص معكوس أو الكلمات بترتيب خاطئ"),
    ("boxes", "مربعات أو حروف منفصلة بدل العربية"),
    ("crash", "اللعبة لا تفتح أو تتوقف"),
    ("partial", "جزء من النص لم يُترجم"),
    ("quality", "الترجمة نفسها ضعيفة"),
    ("screen", "ترجمة الشاشة"),
    ("app", "البرنامج نفسه (الواجهة، التحديث، المنصات)"),
    ("other", "أخرى"),
]


def _shot_dir(entry):
    key = (entry or {}).get("gid") or re.sub(r"[^\w.-]+", "_", (entry or {}).get("name") or "game")[:40]
    return os.path.join(CACHE_DIR, "shots", key)


def save_game_shot(entry, data):
    """يحفظ لقطة من البرنامج (اختصار التصوير أو زر «صوّر اللعبة الآن») ويبقي آخر 12 فقط. يعيد المسار."""
    d = _shot_dir(entry)
    os.makedirs(d, exist_ok=True)
    f = os.path.join(d, "shot-%s-%03d.png" % (time.strftime("%Y%m%d-%H%M%S"), int(time.time() * 1000) % 1000))
    with open(f, "wb") as fh:
        fh.write(data)
    try:
        olds = sorted((os.path.join(d, x) for x in os.listdir(d)), key=os.path.getmtime)
        for x in olds[:-12]:
            os.remove(x)
    except OSError:
        pass
    return f


def _steam_shot_ids(entry, ud):
    """أرقام مجلدات لقطات ستيم لهذه اللعبة: appid، ورقم اختصارها إن كانت لعبة خارجية (32 و64 بت)."""
    ids = set()
    if entry.get("appid"):
        ids.add(str(entry["appid"]))
    root = os.path.normcase(os.path.abspath(entry.get("path") or "")) if entry.get("path") else ""
    try:
        scs = steam_shortcuts(os.path.join(ud, "config", "shortcuts.vdf"))
    except (OSError, ValueError, IndexError):
        scs = []
    for sc in scs:
        exe = os.path.normcase(os.path.abspath((sc.get("exe") or "").strip('"'))) if sc.get("exe") else ""
        mine = (root and exe.startswith(root + os.sep)) or \
            (entry.get("name") and (sc.get("appname") or "").strip().lower() == entry["name"].strip().lower())
        if mine:
            aid = _shortcut_appid(sc)
            ids.update((str(aid), str((aid << 32) | 0x02000000)))
    return ids


def game_shots(entry, since=None, limit=4):
    """أحدث لقطات اللعبة في آخر ساعة: من ستيم (Steam+R1 في ستيم دك، F12 على الحاسب) ومن البرنامج. الأحدث أولاً."""
    if not entry:
        return []
    since = time.time() - 3600 if since is None else since
    found = {}

    def add(folder, exts):
        try:
            names = os.listdir(folder)
        except OSError:
            return
        for x in names:
            f = os.path.join(folder, x)
            if x.lower().endswith(exts) and os.path.isfile(f):
                try:
                    t = os.path.getmtime(f)
                except OSError:
                    continue
                if t >= since:
                    found.setdefault(os.path.realpath(f), (t, f))
    add(_shot_dir(entry), (".png",))
    for root in steam_roots():
        base = os.path.join(root, "userdata")
        try:
            users = [u for u in os.listdir(base) if u.isdigit()]
        except OSError:
            continue
        for u in users:
            ud = os.path.join(base, u)
            for sid in _steam_shot_ids(entry, ud):
                add(os.path.join(ud, "760", "remote", sid, "screenshots"), (".jpg", ".jpeg", ".png"))
    return [f for _t, f in sorted(found.values(), reverse=True)][:limit]


REPORT_SKIP_LOGS = ("last_page.html",)  # صفحة من متصفح اللاعب بحسابه: لا تدخل تقريراً أبداً


def report_parts(path):
    """[(اسم، نص)] لكل ما في ملف تقرير، لعرضه على صاحبه. الصورة باسمها وحجمها."""
    out = []
    with zipfile.ZipFile(path) as z:
        for i in sorted(z.infolist(), key=lambda i: (i.filename != "user_note.txt", i.filename.count("/"), i.filename)):
            d = z.read(i)
            out.append((i.filename, "صورة أرفقتها أنت، %s" % fmt_size(len(d)) if i.filename.startswith("user/") else
                        "ملف غير نصي، %s" % fmt_size(len(d)) if b"\0" in d[:4000] else d.decode("utf-8", "replace")))
    return out


def report_keep_preview(path):
    """التقرير المعروض صار مُرسلاً: ينتقل إلى مجلد التقارير."""
    out = os.path.join(CACHE_DIR, "reports", os.path.basename(path))
    os.replace(path, out)
    return out


def make_report(entry=None, note=None, preview=False, brief=False):
    """ينشئ ملف zip واحداً فيه كل ما يلزم لتشخيص المشكلة، بلا بيانات شخصية (CleanZip ينظف كل ما يُكتب فيه). يعيد مساره.
    note (اختياري): {"kind", "text", "images": [مسارات]} — وصف المستخدم وصوره، تُحفظ في user_note.txt و user/.
    الصور هي ما أرفقه اللاعب بنفسه فقط. preview: للعرض قبل الإرسال، في مجلد يُفرَّغ كل مرة ("auto": مجلد
    التقارير التلقائية). brief: بلا عينات من ملفات اللعبة، وهو ما يُرسل منه إلى خادم التقارير."""
    import platform
    import shutil
    folder = os.path.join(CACHE_DIR, "reports", *([preview if isinstance(preview, str) else "preview"] if preview else []))
    if preview:
        shutil.rmtree(folder, True)
    os.makedirs(folder, exist_ok=True)
    name = re.sub(r"[^\w.-]+", "_", (entry or {}).get("name") or "general")[:40]
    out = os.path.join(folder, "GameArabizer-report-%s-%s.zip" % (name, time.strftime("%Y%m%d-%H%M%S")))

    def tail(p, n=200000, keep_head=8000):
        """آخر n بايت؛ والملف الأطول يحتفظ ببدايته أيضاً: أول السجل فيه أمر التشغيل وإعداداته
        (سجل المشغّل المدمج يغرق بتحذيرات MoltenVK فكان التقرير يحمل نهايته وحدها)."""
        try:
            with open(p, "rb") as f:
                f.seek(0, 2)
                size = f.tell()
                if size <= n:
                    f.seek(0)
                    return f.read()
                f.seek(0)
                first = f.read(keep_head)
                f.seek(size - n)
                last = f.read()
                # القص عند فاصل: نصف مفتاح أو نصف بريد لا يعرفه التنظيف
                first = first[:max(first.rfind(x) for x in b"\n \",;") + 1] or first
                cut = re.search(rb"[\s\",;]", last)
                return first + b"\n\n...[%d bytes cut]...\n\n" % (size - n - keep_head) + last[cut.start() if cut else 0:]
        except OSError:
            return None
    sysinfo = ["Game Arabizer %s" % VERSION, "Platform: %s %s" % (platform.platform(), platform.machine()),
               "Python: %s" % sys.version.split()[0]]
    if sys.platform == "darwin":
        sysinfo.append("macOS: %s" % platform.mac_ver()[0])
    try:
        sysinfo.append("Runners: %s" % detect_runners())
        sysinfo.append("Wine: %s" % (find_wine()[0],))
        sysinfo.append("NW.js: %s" % find_nwjs())
    except Exception as e:  # noqa
        sysinfo.append("runner check failed: %s" % e)
    try:  # ترجمة الشاشة: هل أداة القراءة جاهزة؟ (ستيم دك: Tesseract يُثبَّت تلقائياً في الخلفية)
        be, why = screen_backend()
        sysinfo.append("Screen OCR: %s%s | Tesseract: %s" % (be or "-", (" (%s)" % why) if why else "", tesseract_binary()))
        _am = os.path.join(_tess_dir(), "auto_install.json")
        if os.path.isfile(_am):
            sysinfo.append("Tesseract auto: %s" % open(_am, encoding="utf-8", errors="replace").read()[:400])
        if sys.platform.startswith("linux"):  # وضع الألعاب في ستيم دك: هل صورة gamescope متاحة لترجمة الشاشة؟
            try:
                node = gamescope_node()
            except Exception as e_:  # noqa
                node = "error: %s" % e_
            sysinfo.append("Gamescope: session=%s node=%s | Qt=%s | XDG_SESSION_TYPE=%s" % (
                gamescope_session(), node, os.environ.get("QT_QPA_PLATFORM", ""), os.environ.get("XDG_SESSION_TYPE", "")))
            try:
                sysinfo.append("Gamescope displays: DISPLAY=%s root=%s focused_app=%s overlay_on=%s" % (
                    os.environ.get("DISPLAY"), gamescope_root_display(), gamescope_focused_app(),
                    gamescope_overlay_display()))
            except Exception as e_:  # noqa
                sysinfo.append("Gamescope displays: error %s" % e_)
    except Exception as e:  # noqa
        sysinfo.append("screen check failed: %s" % e)
    with CleanZip(out, ReportCleaner(report_keep(entry))) as z:
        z.writestr("system.txt", "\n".join(sysinfo))
        if note:
            kinds = dict(REPORT_KINDS)
            z.writestr("user_note.txt", "النوع: %s\nاللعبة: %s\nالوقت: %s\n\n%s\n" % (
                kinds.get(note.get("kind"), note.get("kind") or "—"), (entry or {}).get("name") or "عام",
                time.strftime("%Y-%m-%d %H:%M"), (note.get("text") or "").strip()))
        for i, img in enumerate(list((note or {}).get("images") or [])[:4]):
            try:
                if os.path.isfile(img) and os.path.getsize(img) < 12 * 1024 * 1024:
                    z.write(img, "user/%d_%s" % (i + 1, re.sub(r"[^\w.-]+", "_", os.path.basename(img))[-60:]))
            except OSError:
                pass
        try:
            z.writestr("settings.json", json.dumps(_scrub_cfg(load_cfg()), ensure_ascii=False, indent=1, default=str))
        except Exception:  # noqa
            pass
        logs = os.path.join(CACHE_DIR, "logs")
        try:
            for n in sorted(os.listdir(logs)):
                p = os.path.join(logs, n)
                if n in REPORT_SKIP_LOGS:
                    continue
                if n == "last_crash.log":  # سجل انهيار إصدار أقدم يشوّش التشخيص
                    try:
                        if VERSION not in open(p, encoding="utf-8", errors="replace").readline():
                            continue
                    except OSError:
                        continue
                if os.path.isfile(p) and time.time() - os.path.getmtime(p) < 7 * 86400:
                    d = tail(p)
                    if d is not None:
                        z.writestr("logs/" + n, d)
        except OSError:
            pass
        if not entry:  # تقرير عام: محتوى مجلد كل لعبة وطريقة تشغيلها، لتشخيص الاكتشاف
            rows = []
            for e in lib_load():
                r = e.get("path", "")
                try:
                    how = find_launch(e) if os.path.exists(r) else None
                    top = sorted(os.listdir(r))[:60] if os.path.isdir(r) else []
                    www = sorted(os.listdir(os.path.join(r, "www")))[:30] if os.path.isdir(os.path.join(r, "www")) else []
                except Exception as ex:  # noqa
                    how, top, www = str(ex), [], []
                rows.append({"name": e.get("name"), "engine": e.get("engine"), "path": r,
                             "launch": how, "native": e.get("native"), "runner": e.get("runner"),
                             "files": top, "www": www})
            z.writestr("library.json", json.dumps(rows, ensure_ascii=False, indent=1, default=str))
        if entry:
            z.writestr("game/library_entry.json", json.dumps(entry, ensure_ascii=False, indent=1, default=str))
            root = entry.get("path", "")
            try:  # نسخ اللعبة نفسها في المكتبة (ستيم دك: «ظهرت مرتين بعد التعريب»): نفس الاسم أو رقم Steam أو المجلد
                def _rp(q_):
                    return os.path.normcase(os.path.realpath(q_ or ""))
                nm_ = re.sub(r"\W+", "", (entry.get("name") or "").lower())
                same = [dict(x, realpath=_rp(x.get("path"))) for x in lib_load()
                        if (nm_ and re.sub(r"\W+", "", (x.get("name") or "").lower()) == nm_)
                        or (entry.get("appid") and str(x.get("appid") or "") == str(entry.get("appid")))
                        or _rp(x.get("path")) == _rp(root)]
                z.writestr("game/library_same_game.json", json.dumps(same, ensure_ascii=False, indent=1, default=str))
            except Exception as ex:  # noqa
                z.writestr("game/library_same_game.json", str(ex))
            try:
                how = find_launch(entry)
                z.writestr("game/launch.txt", json.dumps(how, ensure_ascii=False, default=str))
            except Exception:  # noqa
                pass
            try:  # ما يراه البرنامج في اللعبة: المحرك وسبب عدم وجود نصوص (مثل أرشيف مشفّر)
                di = detect_game(root)
                z.writestr("game/detect.txt", json.dumps({k: v for k, v in di.items() if k in (
                    "engine", "label", "note", "root", "ue_pak", "pck", "asar", "archive")} | {
                    "n_files": len(di.get("files") or [])}, ensure_ascii=False, indent=1, default=str))
                listing = []
                samples = []
                for r, ds, fs in os.walk(root):  # شجرة الملفات (عمق 8) لمعرفة شكل اللعبة
                    ds[:] = [d for d in ds if d not in (BACKUP_DIR, "locales", "swiftshader", "save", "saves")
                             and not d.startswith(".") and not d.endswith(".framework")][:80]
                    depth = os.path.relpath(r, root).count(os.sep) + (0 if r == root else 1)
                    if depth > 8:
                        ds[:] = []
                        continue
                    for fn in fs:  # ملفات تعرّف المحرك (لألعاب HTML / Electron / NW.js)
                        if fn in ("package.json", "main.js", "index.html", "game.js", "config.json") and len(samples) < 12:
                            samples.append(os.path.join(r, fn))
                    for fn in fs[:80]:
                        try:
                            sz = os.path.getsize(os.path.join(r, fn))
                        except OSError:
                            sz = -1
                        listing.append("%s\t%d" % (os.path.relpath(os.path.join(r, fn), root), sz))
                    if len(listing) > 6000:
                        break
                # عيّنة من بداية أكبر ملفات النصوص/السكربت (لمعرفة صيغة الحوارات في المحركات غير المدعومة)
                big = []
                for line in listing:
                    rel, _, sz = line.rpartition("\t")
                    low = rel.lower()
                    if low.endswith((".js", ".json", ".txt", ".csv", ".xml", ".ks", ".lua", ".yaml", ".yml", ".dat", ".lang")) \
                            and "node_modules" not in low and "/lib/" not in low and not low.startswith("save"):
                        try:
                            big.append((int(sz), rel))
                        except ValueError:
                            pass
                for _sz, rel in sorted(big, reverse=True)[:4]:
                    samples.append(os.path.join(root, rel))
                if di.get("engine") == "rpgmaker":  # أسماء الممثلين الأصلية (\\n[7] = Sis): لفهم أخطاء الترجمة
                    for d in di.get("data_dirs") or [di.get("data_dir")]:
                        c = os.path.join(rpgm_original_dir(di.get("root") or root, d), "Actors.json") if d else ""
                        if c and os.path.isfile(c):
                            samples.append(c)
                for sp in () if brief else samples:
                    try:
                        nm = "game/samples/" + os.path.relpath(sp, root).replace(os.sep, "__")
                        with open(sp, "rb") as fh:
                            data = fh.read()
                        z.writestr(nm, data[:40000])
                        if len(data) > 200000:  # مقاطع من وسط الملفات الكبيرة (الحوارات غالباً بعد التعريفات)
                            for pct in (25, 50, 75):
                                a = len(data) * pct // 100
                                z.writestr("%s.at%d" % (nm, pct), data[a:a + 25000])
                    except Exception:  # noqa
                        pass
                z.writestr("game/tree.txt", "\n".join(listing))
                eng = "" if brief else di.get("engine")
                if eng == "wolf":
                    _report_wolf_archives(z, di.get("root") or root)
                if eng == "gamemaker" and di.get("gm_data"):
                    try:
                        _report_gamemaker(z, di)
                    except Exception as ex:  # noqa
                        z.writestr("game/gamemaker/error.txt", "%s" % ex)
                if eng == "pgmmv":
                    try:
                        _report_pgmmv(z, di)
                    except Exception as ex:  # noqa
                        z.writestr("game/pgmmv/error.txt", "%s" % ex)
                _cc = None if brief else is_cocos_game(di.get("root") or root)
                if _cc:
                    try:
                        _report_cocos(z, _cc)
                    except Exception as ex:  # noqa
                        z.writestr("game/cocos/error.txt", "%s" % ex)
                if di.get("engine") == "custom":  # محرك غير معروف: بداية أكبر الملفات بالست عشري لمعرفة صيغتها
                    known = (".exe", ".dll", ".ini", ".txt", ".log", ".png", ".jpg", ".ogg", ".wav", ".mp3", ".mp4")
                    heads = []
                    for line in listing:
                        rel, _, sz = line.rpartition("\t")
                        if not rel.lower().endswith(known) and sz.lstrip("-").isdigit():
                            heads.append((int(sz), rel))
                    rows = []
                    for sz, rel in sorted(heads, reverse=True)[:6]:
                        try:
                            with open(os.path.join(root, rel), "rb") as fh:
                                b = fh.read(256)
                            rows.append("%s\t%d\n%s\n" % (rel, sz, " ".join(
                                b[i:i + 32].hex(" ") for i in range(0, len(b), 32))))
                        except OSError:
                            pass
                    if rows:
                        z.writestr("game/file_heads.txt", "\n".join(rows))
                # سجلات إضافات الترجمة داخل اللعبة (هل حمّلتها اللعبة؟ وأين توقفت؟)
                mtimes = []
                for line in listing:
                    rel = line.rpartition("\t")[0]
                    low = rel.replace("\\", "/").lower()
                    base = low.rsplit("/", 1)[-1]
                    if base in ("ue4ss.log", "logoutput.log", "mods.txt", "ue4ss-settings.ini", "missing.txt") or \
                            ("/arabizerlive/" in low and base.endswith((".txt", ".tsv", ".log"))) or \
                            (base.endswith(".log") and "/bepinex/" in low):
                        d = tail(os.path.join(root, rel), 150000)
                        if d is not None:
                            z.writestr("game/plugin_logs/" + rel.replace("\\", "/").replace("/", "__"), d)
                            try:
                                mtimes.append("%s\t%d" % (rel.replace("\\", "/"), os.path.getmtime(os.path.join(root, rel))))
                            except OSError:
                                pass
                if mtimes:  # سجل لم يتغير بعد آخر تشغيل = الإضافة لم تعمل (لا تحكم من محتواه القديم)
                    z.writestr("game/plugin_logs_mtime.txt", "last_played\t%d\n%s\n" % (
                        int(entry.get("last_played") or 0), "\n".join(mtimes)))
            except Exception as ex:  # noqa
                z.writestr("game/detect.txt", "error: %s" % ex)
            try:  # «تحدّثت اللعبة بعد آخر تعريب» بعد اللعب (تقرير Chained Echoes): أي ملفات تغيّرت ومتى
                z.writestr("game/update_check.json", json.dumps({
                    "check": game_update_check(root), "now": time.time(),
                    "fingerprint": json.load(open(os.path.join(root, BACKUP_DIR, FP_NAME), encoding="utf-8"))
                    if os.path.isfile(os.path.join(root, BACKUP_DIR, FP_NAME)) else None},
                    ensure_ascii=False, indent=1, default=str)[:400000])
            except Exception as ex:  # noqa
                z.writestr("game/update_check.json", json.dumps({"error": str(ex)}))
            try:
                _report_ue_paks(z, root, **({"max_total": 0} if brief else {}))
            except Exception as ex:  # noqa
                z.writestr("game/pak/error.txt", "%s" % ex)
            for rel in ("BepInEx/LogOutput.log", "BepInEx/config/AutoTranslatorConfig.ini",
                        "BepInEx/ArabizerTMPFont.status.txt", "BepInEx/config/com.arabizer.tmpfont.cfg",
                        "_arabizer_backup/unity_assets_summary.txt", "_arabizer_backup/unity_assets_apply.log",
                        "doorstop_config.ini") + (() if brief else ("BepInEx/Translation/ar/Text/_AutoGeneratedTranslations.txt",)):
                d = tail(os.path.join(root, *rel.split("/")), 60000)  # Unity: سجل الإضافة وإعداداتها وعينة الترجمات
                if d is not None:
                    z.writestr("game/" + rel.replace("/", "__"), d)
            g, base = _renpy_base(root)
            files = []
            if g:
                files += [os.path.join(g, "arabizer_debug.txt")]
            if base:
                files += [os.path.join(base, n) for n in ("traceback.txt", "errors.txt", "log.txt")]
            for p in files:
                d = tail(p, 100000)
                if d is not None:
                    z.writestr("game/" + os.path.basename(p), d)
            if g and entry.get("engine") == "renpy" and not brief:
                try:  # شاشة الحوار وأنماطها: لفهم مشاكل الاتجاه والمواضع
                    out_l = []
                    for fp in _walk_files(g, {".rpy"})[:400]:
                        if os.path.basename(fp).startswith("zz_arabizer"):
                            continue
                        try:
                            lines = open(fp, encoding="utf-8", errors="replace").read().split("\n")
                        except OSError:
                            continue
                        for i, ln in enumerate(lines):
                            if re.match(r"\s*screen\s+(say|nvl|choice)\b", ln):
                                out_l.append("=== %s:%d" % (os.path.relpath(fp, g), i + 1))
                                out_l += lines[i:i + 45]
                            elif re.search(r"say_dialogue|say_label|namebox|dialogue_(xpos|ypos|width|text_xalign)|"
                                           r"text_align|textalign|config\.rtl|character_id_prefixes", ln):
                                out_l.append("%s:%d: %s" % (os.path.relpath(fp, g), i + 1, ln.strip()[:200]))
                    rpyc = len(_walk_files(g, {".rpyc"}))
                    out_l.insert(0, "rpy files: %d, rpyc files: %d" % (len(_walk_files(g, {".rpy"})), rpyc))
                    z.writestr("game/renpy_screens.txt", "\n".join(out_l)[:400000])
                except Exception as ex:  # noqa
                    z.writestr("game/renpy_screens_error.txt", str(ex))
            if entry.get("engine") == "rpgmaker" and not brief:
                try:
                    _rpgm_report(z, root)
                except Exception as ex:  # noqa
                    z.writestr("game/rpgm_report_error.txt", str(ex))
            try:
                listing = []
                for n in sorted(os.listdir(root))[:200]:
                    listing.append(n + ("/" if os.path.isdir(os.path.join(root, n)) else ""))
                z.writestr("game/folder_listing.txt", "\n".join(listing))
            except OSError:
                pass
        if z.withheld:  # ملفات بقي فيها أثر بعد التنظيف: نذكر أسماءها فقط
            z.writestr("withheld.txt", "\n".join(z.withheld))
        try:
            z.writestr("digest.json", json.dumps(report_digest(z.read, set(z.namelist()), (note or {}).get("kind")),
                                                 ensure_ascii=False))
        except Exception as ex:  # noqa — الملخص زيادة: خطأ فيه لا يمنع التقرير
            z.writestr("digest_error.txt", str(ex))
    return out


def _rpgm_report(z, root):
    """لألعاب RPG Maker: قائمة الإضافات وعينات من النصوص التي بقيت بالإنجليزية ومكانها."""
    info = detect_game(root)
    lines = ["detect: engine=%s data_dir=%s" % (info.get("engine"), info.get("data_dir")),
             "run dir (nwjs): %s" % rpgm_app_dir(root)]
    # كل نسخ بيانات اللعبة داخل المجلد (قد توجد أكثر من نسخة: www ونسخة داخل تطبيق الماك)
    datas = []
    for r, dirs, files in os.walk(root):
        depth = r[len(root):].count(os.sep)
        dirs[:] = [d for d in dirs if d not in ("img", "audio", "movies", "fonts", "_arabizer_backup", "save", "icon")] if depth < 7 else []
        if depth <= 3 or "app.nw" in r:
            lines.append("  " * depth + os.path.basename(r) + "/  [" + ", ".join(sorted(files)[:12]) + "]")
        if "System.json" in files:
            datas.append(r)
    for d in datas:
        try:
            sysj = json.load(open(os.path.join(d, "System.json"), encoding="utf-8-sig"))
            lines.append("DATA %s | title=%r | Arabic=%s" % (d, sysj.get("gameTitle"), has_arabic(json.dumps(sysj, ensure_ascii=False))))
        except Exception as ex:  # noqa
            lines.append("DATA %s | error %s" % (d, ex))
        for pjn in ("package.json", os.path.join("..", "package.json"), os.path.join("..", "..", "package.json")):
            pj_ = os.path.normpath(os.path.join(d, pjn))
            if os.path.isfile(pj_):
                lines.append("  package.json %s: %s" % (pj_, open(pj_, encoding="utf-8", errors="replace").read()[:600]))
    z.writestr("game/structure.txt", "\n".join(lines))
    dd = info.get("data_dir") or (datas[0] if datas else None)
    if not dd:
        return
    base = os.path.dirname(dd)
    pj = os.path.join(base, "js", "plugins.js")
    if os.path.isfile(pj):
        t = open(pj, encoding="utf-8", errors="replace").read()
        z.writestr("game/plugins.js", t[:400000])
    # إضافات العرض والحوار (لمعرفة كيف ترسم اللعبة النص)
    pdir = os.path.join(base, "js", "plugins")
    total = 0
    try:
        for n in sorted(os.listdir(pdir)):
            if n.endswith(".js") and re.search(r"convo|choice|message|text|gui|window|title|font|core|menu|dialog|lamb", n, re.I):
                p = os.path.join(pdir, n)
                sz = os.path.getsize(p)
                if total + sz > 4000000:
                    break
                total += sz
                z.write(p, "game/plugins/" + n)
    except OSError:
        pass
    found = []
    latin = re.compile(r"[A-Za-z]{3,}")

    def walk(x, path):
        if len(found) >= 1500:
            return
        if isinstance(x, dict):
            code = x.get("code")
            for k, v in x.items():
                walk(v, path + ("/code%s" % code if code is not None and k == "parameters" else "/" + str(k)))
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, path + "[%d]" % i if len(path) < 120 else path)
        elif isinstance(x, str):
            if latin.search(x) and not has_arabic(x) and len(x.strip()) > 3 and not re.match(r"^[\w./-]+$", x):
                found.append("%s\t%s" % (path, x[:200].replace("\n", "\\n")))
    for d in (datas or [dd]):
        tag = os.path.relpath(d, root)
        for n in sorted(os.listdir(d)):
            if n.endswith(".json"):
                try:
                    walk(json.load(open(os.path.join(d, n), encoding="utf-8-sig")), tag + "/" + n)
                except Exception:  # noqa
                    pass
    z.writestr("game/untranslated_samples.txt", "\n".join(found))
    try:
        z.writestr("game/data_files.txt", "\n".join(sorted(os.listdir(dd))))
        pics = os.path.join(base, "img", "pictures")
        if os.path.isdir(pics):
            z.writestr("game/pictures.txt", "\n".join(sorted(os.listdir(pics))[:800]))
    except OSError:
        pass


def reveal_file(path):
    import subprocess
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["open", "-R", path])
        elif os.name == "nt":
            subprocess.Popen(["explorer", "/select,", path])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(path)])
    except Exception:  # noqa
        pass


def renpy_crash_info(root, since):
    """إن كتبت لعبة Ren'Py تقرير خطأ بعد وقت التشغيل، يعيد (المسار، النص)."""
    _g, base = _renpy_base(root)
    if not base:
        return None
    for n in ("traceback.txt", "errors.txt"):
        p = os.path.join(base, n)
        try:
            if os.path.getmtime(p) >= since - 2:
                return p, open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            pass
    return None


def explain_renpy_error(text):
    """شرح مختصر بالعربية لسبب خطأ Ren'Py. يعيد (من_التعريب؟، الشرح)."""
    lines = [l for l in text.splitlines() if l.strip()]
    last = next((l.strip() for l in reversed(lines) if re.match(r"\s*\w*(Error|Exception)\b", l.strip())), "")
    where = next((l.strip() for l in lines if 'File "game/' in l), "")
    if "zz_arabizer" in text:
        return True, ("الخطأ من ملف التعريب الذي أضافه البرنامج داخل اللعبة.\n"
                      "أوقف التعريب مؤقتاً لتعمل اللعبة، وأرسل التقرير لإصلاحه.")
    if re.search(r"text tag|TextTag|interpolat|KeyError|format|unclosed|Unknown text", text, re.I):
        return None, ("قد يكون السبب جملة مترجمة كسرت رمزاً داخل النص (مثل {b} أو [name]).\n"
                      "جرّب إيقاف التعريب مؤقتاً: إن عملت اللعبة فالمشكلة من الترجمة.\n\n%s\n%s" % (where, last))
    return False, ("يبدو أن الخطأ من اللعبة نفسها وليس من التعريب.\n"
                   "للتأكد: أوقف التعريب مؤقتاً وشغّلها، فإن ظهر نفس الخطأ فهو من اللعبة.\n\n%s\n%s" % (where, last))


def renpy_script_enabled(root):
    g, _b = _renpy_base(root)
    if not g:
        return None
    if os.path.exists(os.path.join(g, "zz_arabizer.rpy")):
        return True
    if os.path.exists(os.path.join(g, "zz_arabizer.rpy.off")):
        return False
    return None


def renpy_set_script(root, enable):
    """إيقاف/إعادة تفعيل ملف التعريب داخل لعبة Ren'Py دون حذف أي ترجمة."""
    g, _b = _renpy_base(root)
    if not g:
        return False
    for ext in (".rpy", ".rpyc"):
        on, off = os.path.join(g, "zz_arabizer" + ext), os.path.join(g, "zz_arabizer" + ext + ".off")
        src, dst = (off, on) if enable else (on, off)
        if os.path.exists(src):
            if os.path.exists(dst):
                os.remove(dst)
            os.replace(src, dst)
    return renpy_script_enabled(root) is bool(enable)




# ---------------- مراقب تجمّد الواجهة: أين يقف البرنامج حين لا يستجيب؟ ----------------
# (المستخدم على ستيم دك: «بمجرد ما أفتح البرنامج شوي يتجمد»). مؤقت في الواجهة يكتب نبضة كل 200 مللي ثانية؛
# إن تأخرت النبضة ثانيتين يُحفظ ما تنفّذه الواجهة لحظتها في logs/ui_freeze.log (يدخل التقرير).
UI_FREEZE_LOG = os.path.join(CACHE_DIR, "logs", "ui_freeze.log")


def screen_asleep():
    """ماك: الشاشة مطفأة، أو الجهاز استيقظ لحظات ليُحدّث بياناته (DarkWake). غيره: لا نعرف، فلا."""
    if sys.platform != "darwin":
        return False
    try:
        import ctypes
        cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        return bool(cg.CGDisplayIsAsleep(cg.CGMainDisplayID()))
    except (OSError, AttributeError):
        return False


def sleep_gap():
    """الفرق بين ساعة اليوم ووقت عمل الجهاز: يكبر بقدر ما نام."""
    if os.name == "nt":  # monotonic على ويندوز يعدّ النوم أيضاً
        import ctypes
        t = ctypes.c_ulonglong()
        ctypes.windll.kernel32.QueryUnbiasedInterruptTime(ctypes.byref(t))
        return time.time() - t.value / 1e7
    return time.time() - time.monotonic()


def ui_freeze_watch(hb, main_ident, limit=2.0, logp=None, asleep=screen_asleep, gap=sleep_gap):
    import traceback
    logp = logp or UI_FREEZE_LOG

    def app_mtime():
        try:
            return os.stat(__file__).st_mtime_ns
        except (OSError, NameError):
            return None
    app_t = app_mtime()

    def lines(fr):
        if app_mtime() == app_t:
            return traceback.format_stack(fr)
        # تحديث بدّل ملف البرنامج وهو يعمل: أسطره من الملف الجديد خاطئة، فالمكان وحده
        return ['  File "%s", line %d, in %s\n' % (f.f_code.co_filename, n, f.f_code.co_name) for f, n in traceback.walk_stack(fr)][::-1]

    def write(txt):
        try:
            os.makedirs(os.path.dirname(logp), exist_ok=True)
            if os.path.isfile(logp) and os.path.getsize(logp) > 300000:
                with open(logp, encoding="utf-8", errors="replace") as f:
                    keep = f.read()[-100000:]
                with open(logp, "w", encoding="utf-8") as f:
                    f.write(keep)
            with open(logp, "a", encoding="utf-8") as f:
                f.write(txt)
        except OSError:
            pass

    def stack():
        frames = sys._current_frames()
        fr = frames.get(main_ident)
        out = "".join(lines(fr)[-14:]) if fr is not None else "(لا يوجد)\n"
        # والخيوط الأخرى: الواجهة قد تنتظر خيطاً يمسك بايثون (تعريب يحفظ ملفاً ضخماً، فك أرشيف...)
        names = {t.ident: t.name for t in threading.enumerate()}
        for tid, f2 in frames.items():
            if tid == main_ident or names.get(tid) == "ui-freeze-watch":
                continue
            st = lines(f2)[-4:]
            if any(("/threading.py" in x and "wait" in x) or "selectors.py" in x or "queue.py" in x
                   or "in _worker" in x for x in st[-2:]):
                continue  # خيط ينتظر فقط
            out += "  [خيط %s]\n" % names.get(tid, tid) + "".join(st)
        return out

    def loop():
        state = None  # (بداية التجمّد، آخر عيّنة، عددها)
        awake, was = 0.0, gap()  # آخر لحظة كان الجهاز فيها نائماً: التأخر يُحسب بعدها
        while True:
            time.sleep(0.5)
            now, g = time.monotonic(), gap()
            slept, was = abs(g - was) > 1, g
            if slept or (now - max(hb[0], awake) > limit and asleep()):  # لا أحد أمام البرنامج (ثلاثة إنذارات كاذبة، 5.214.0)
                if state is not None:
                    write("-- نام الجهاز أو انطفأت شاشته\n")
                state, awake = None, now
                continue
            lag = now - max(hb[0], awake)
            if lag > limit:
                if state is None:
                    state = [now - lag, now, 1, time.process_time()]
                    write("\n== %s  Game Arabizer %s — الواجهة لا تستجيب منذ %.1f ث:\n%s"
                          % (time.strftime("%Y-%m-%d %H:%M:%S"), VERSION, lag, stack()))
                elif now - state[1] > (0.4 if state[2] < 4 else 6):  # هل تغيّر المكان؟ أربع متقاربة: تجمّد 3 ثوانٍ كانت له عيّنة واحدة لا تقول السبب
                    state[1:3] = now, state[2] + 1
                    write("-- بعد %.1f ث:\n%s" % (lag, stack()))
            elif state is not None:
                # عمل المعالج في أثنائه: قريب من المدة = حساب طويل، وقريب من الصفر = انتظار النظام (الصوت، القرص، النافذة)
                write("-- انتهى التجمّد بعد %.1f ث، عمل المعالج بعد رصده %.1f ث\n" % (hb[0] - state[0], time.process_time() - state[3]))
                state = None
    threading.Thread(target=loop, daemon=True, name="ui-freeze-watch").start()
