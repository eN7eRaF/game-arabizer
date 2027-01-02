# @arabizer-part indent=0
# ---------------- التعريب بضغطة واحدة ----------------
def arabize_game(folder, cfg, cb):
    """ينفّذ التعريب الكامل ويعيد dict: ok, title, message, info, proj."""
    wrap, strip = cfg_wrap(cfg), bool(cfg.get("strip"))
    cb.stage(0)
    cb.status("جارٍ فحص اللعبة...")
    info = detect_game(folder)
    cb.log("المحرك المكتشف: %s" % info["label"])

    def done_result(proj, title, message):
        total = len(proj.sources()) if proj else 0
        done = sum(1 for s in proj.sources() if proj.memory.get(s)) if proj else 0
        lib_update(info, total, done)
        try:
            chk = verify_game(info["root"], proj)
            if chk:
                message = message + "\n\n🩺 فحص السلامة:\n" + verify_summary(chk)
        except Exception as e:  # noqa
            cb.log("تعذر فحص السلامة: %s" % e)
        cb.stage(4)
        cb.progress(1, 1)
        return {"ok": True, "title": title, "message": message, "info": info, "proj": proj,
                "total": total, "done": done}

    # ---------- Unity ----------
    if info["engine"] == "unity":
        cb.stage(1)
        src_lang = cfg.get("source_lang", "en")
        # الترجمة أثناء اللعب (BepInEx + XUnity) إن كانت اللعبة تدعمها
        cb.status("جارٍ تثبيت إضافة الترجمة أثناء اللعب...")
        live_err = None
        try:
            u = install_unity_mod(info["root"], cb.log, cb.progress, src_lang)
        except RuntimeError as e:
            live_err = str(e)
            u = unity_info(info["root"])
            cb.log("الترجمة أثناء اللعب غير متاحة لهذه اللعبة (%s) — نعرّب داخل ملفاتها." % e)
        # التعريب داخل ملفات اللعبة نفسها: تلقائياً حين لا تعمل BepInEx (مثل IL2CPP على الماك)، أو إن فعّله
        # المستخدم لهذه اللعبة. مع BepInEx شغالة يكفي XUnity: تعديل الملفات أخطر (جمّد FINAL FANTASY VI PR).
        offline = []
        if not live_err and u.get("il2cpp") and u.get("tmp") and xunity_no_bundles(info["root"]) \
                and not (lib_get(info["root"]) or {}).get("unity_infile"):
            cb.log("XUnity لا يستطيع تحميل خط عربي في هذه اللعبة (بلا AssetBundle): نعرّب داخل ملفاتها أيضاً "
                   "وندمج الحروف العربية في خطوطها")
            lib_set(info["root"], unity_infile=True)
        if not live_err and unity_live_dead(info["root"]) and not (lib_get(info["root"]) or {}).get("unity_infile"):
            cb.log("إضافة الترجمة أثناء اللعب (BepInEx) لم تعمل في آخر تشغيل لهذه النسخة: نعرّب داخل ملفاتها أيضاً")
            lib_set(info["root"], unity_infile=True)
        if unity_letter_dialogue(u) and not (lib_get(info["root"]) or {}).get("unity_infile"):
            cb.log("هذه اللعبة ترسم الحوار حرفاً حرفاً فلا تراه إضافة الترجمة: نعرّب داخل ملفاتها أيضاً")
            lib_set(info["root"], unity_infile=True)
        if live_err or (lib_get(info["root"]) or {}).get("unity_infile"):
            cb.status("جارٍ استخراج النصوص من ملفات اللعبة نفسها...")
            try:
                offline = unity_assets_extract(info["root"], cb.log, src_lang, cb.progress)
            except Exception as e:  # noqa
                cb.log("تعذرت قراءة ملفات Unity مباشرة: %s" % e)
            if live_err and not offline and not unity_assets_index(info["root"]):
                raise RuntimeError(live_err)
        elif unity_assets_index(info["root"]):
            unity_assets_revert(info["root"], cb.log)
        prefill, said = [], getattr(_unity_assets_scan, "said", []) if offline else []
        if not live_err and not offline and cfg.get("unity_prefill", True) is not False:
            # الترجمة المباشرة تعمل: نقرأ نصوص الملفات (بلا تعديلها) ونترجمها مقدماً لإضافة XUnity
            cb.status("جارٍ قراءة نصوص اللعبة لترجمتها مقدماً...")
            try:
                prefill = unity_assets_extract(info["root"], cb.log, src_lang, cb.progress, write_index=False)
                said = getattr(_unity_assets_scan, "said", [])
            except Exception as e:  # noqa
                cb.log("تعذرت قراءة ملفات Unity للترجمة المسبقة: %s" % e)
        keys, mem = unity_load(info)
        if prefill:
            ks = set(keys)
            keys += [k for k in prefill if k not in ks]
        proj = Project()
        proj.files = [{"path": info["root"], "root": info["root"], "handler": None,
                       "entries": [(str(i), k) for i, k in enumerate(keys)]}]
        proj.memory = mem
        if proj.missing() or said or split_todo(proj, info["root"], cfg=cfg):   # المترجم كله قد يكون صحّحه من يتكلم
            cb.stage(2)
            translate_project(proj, cfg, cb, draft_root=info["root"], said=said)
        cb.stage(3)
        cb.status("جارٍ كتابة التعريب والخط العربي داخل ملفات اللعبة...")
        unity_save(info, proj.memory, wrap, cb.log)
        if prefill:
            unity_prefill_write(info["root"], prefill, proj.memory, wrap, cb.log)
        if IS_LINUX and live_err is None:  # Proton يحمّل BepInEx (winhttp) بلا خيارات إطلاق يدوية
            try:
                _dl = proton_overrides_for(info["root"])
                if _dl:
                    proton_dll_override(info["root"], _dl, cb.log)
            except Exception:  # noqa
                pass
        res = done_result(proj, "✔ تم تعريب اللعبة!" if live_err else "✔ تم تجهيز اللعبة للتعريب!",
                          _unity_tips(u, offline=bool(offline), live=live_err is None))
        if live_err:
            why = unity_weak_reason(info["root"], len(keys))
            if why:  # عُرّبت القوائم فقط: حوار اللعبة مشفّر أو داخل كودها — ترجمة الشاشة تكمله
                cb.log(why)
                res["screen_offer"] = why
                res["message"] += "\n\n⚠ " + why + "\nلبقية النصوص شغّل «ترجمة الشاشة» من صفحة اللعبة."
        return res

    # ---------- Ren'Py ----------
    if info["engine"] == "renpy":
        cb.stage(1)
        old = find_backups(info["root"])
        mem = renpy_load_memory(info, old)
        if old:
            cb.status("إصلاح تعريب سابق: استرجاع ملفات اللعبة الأصلية...")
            cb.log("استُرجع %d ملف أصلي من تعريب سابق" % restore_original(info["root"]))
        cb.status("جارٍ استخراج نصوص اللعبة (بدون تعديل أي ملف)...")
        info["speakers"], info["said"] = [], []
        texts = renpy_extract(info["game_dir"], cb.log, info["speakers"], info["said"])
        cb.log("Ren'Py — %d نص للحوار والواجهة" % len(texts))
        proj = Project()
        proj.files = [{"path": info["game_dir"], "root": info["root"], "handler": None,
                       "entries": [(str(i), t) for i, t in enumerate(texts)]}]
        proj.memory = mem
        cb.stage(2)
        ensure_names(info, proj, cfg, cb)
        mine = manual_load(info["root"])
        proj.memory.update({k: v for k, v in stat_labels(texts).items() if k not in mine and k not in info["speakers"]})
        translate_project(proj, cfg, cb, draft_root=info["root"], said=info.pop("said"))
        cb.stage(3)
        renpy_install(info, proj.memory, cb.log)
        if info.get("renpy_web"):
            renpy_web_pack(info["root"], info["game_dir"], cb.log)
        if not texts:
            return done_result(proj, "✔ تم تجهيز اللعبة!",
                               "نصوص هذه اللعبة مضغوطة، لذلك ستُترجم أثناء اللعب:\n"
                               "شغّل اللعبة واترك هذا البرنامج مفتوحاً، وكل جملة تظهر ستتحول للعربية وتُحفظ.")
        done = sum(1 for t in texts if proj.memory.get(t))
        return done_result(proj, "✔ تم تعريب اللعبة!",
                           "النصوص المترجمة: %d من %d\n\n"
                           "لم يُعدَّل أي ملف من ملفات اللعبة؛ أُضيف ملفان صغيران فقط داخل مجلد game.\n"
                           "اترك هذا البرنامج مفتوحاً أثناء اللعب لتُترجم أي نصوص إضافية تلقائياً." % (done, len(texts)))

    # ---------- RPG Maker 2000 / 2003: ملفات ترجمة EasyRPG Player (لا نعدّل ملفات اللعبة) ----------
    if info["engine"] == "rm2k":
        cb.stage(1)
        cb.status("تم اكتشاف %s — جارٍ استخراج النصوص..." % info["label"])
        try:
            ext, keys, mem = rm2k_load(info)
        except Exception as e:  # noqa
            return {"ok": False, "title": "تعذرت قراءة ملفات اللعبة", "info": info, "proj": None,
                    "message": "RPG Maker 2000/2003: %s" % e}
        if not keys:
            return {"ok": False, "title": "لا توجد نصوص", "info": info, "proj": None,
                    "message": "لم أجد رسائل أو أسماء قابلة للترجمة في قاعدة البيانات والخرائط."}
        proj = Project()
        proj.files = [{"path": info["root"], "root": info["root"], "handler": None,
                       "entries": [(str(i), k) for i, k in enumerate(keys)]}]
        proj.memory = mem
        cb.log("RPG Maker 2000/2003: %d نص (رسائل وخيارات وقاعدة البيانات)" % len(keys))
        cb.stage(2)
        ensure_names(info, proj, cfg, cb)
        translate_project(proj, cfg, cb, draft_root=info["root"])
        cb.stage(3)
        cb.status("جارٍ كتابة ملفات الترجمة والخط العربي...")
        rm2k_save(info, proj.memory, game_wrap(info, cfg), cb.log, ext)
        done = sum(1 for s in proj.sources() if proj.memory.get(s))
        msg = ("المحرك: %s\nالنصوص المترجمة: %d من %d\n\n"
               "الترجمة في مجلد Language/%s داخل اللعبة، وملفات اللعبة نفسها لم تتغير.\n"
               "شغّل اللعبة بـ EasyRPG Player (مجاني، على macOS وWindows وLinux وSteam Deck) واختر «العربية» من شاشة "
               "البداية. RPG_RT.exe الأصلي لا يعرض العربية." % (info["label"], done, len(keys), RM2K_LANG_DIR))
        return done_result(proj, "✔ تم تعريب اللعبة!", msg)

    # ---------- Godot / Unreal / WOLF بلا ملفات نصوص قابلة للتعريب: تُترجم أثناء اللعب ----------
    if not info["files"] and info["engine"] in LIVE_ENGINES:
        cb.stage(1)
        cb.status("جارٍ إضافة الترجمة أثناء اللعب إلى اللعبة...")
        if install_engine_live(info, cb.log):
            return done_result(None, "✔ تم تجهيز اللعبة للتعريب أثناء اللعب!", live_tips(info))

    # ---------- بقية المحركات (تعديل مع نسخة احتياطية) ----------
    if not info["files"]:
        return {"ok": False, "title": "لم يُعثر على نصوص قابلة للتعريب", "info": info, "proj": None,
                "message": info["note"] or "لم أجد ملفات نصوص في هذا المجلد. تأكد أنك اخترت مجلد اللعبة الرئيسي."}
    cb.stage(1)
    cb.status("تم اكتشاف %s — جارٍ استخراج النصوص..." % info["label"])
    proj = prepare_in_place(info, cb.log)
    if not proj.files:
        if info["engine"] == "wolf" and install_engine_live(info, cb.log):  # فشل تعريب الملفات كله: المباشر وحده
            return done_result(None, "✔ تم تجهيز اللعبة للتعريب أثناء اللعب!", live_tips(info))
        return {"ok": False, "title": "لا توجد نصوص", "info": info, "proj": None,
                "message": "الملفات موجودة لكن لا تحتوي نصوصاً قابلة للترجمة."}
    cb.stage(2)
    ensure_names(info, proj, cfg, cb)
    translate_project(proj, cfg, cb, draft_root=info["root"], said=talk_rpgm(proj))
    cb.stage(3)
    cb.status("جارٍ تطبيق التعريب على اللعبة...")
    mode = game_mode(info)
    wrap = game_wrap(info, cfg)
    n = finish_in_place(info, proj, mode, wrap, strip, cb.log)
    total = len(proj.sources())
    done = sum(1 for s in proj.sources() if proj.memory.get(s))
    msg = ("المحرك: %s\nالملفات المعدّلة: %d\nالنصوص المترجمة: %d من %d\n\n"
           "شغّل اللعبة الآن. الأصل محفوظ، وللتراجع اضغط «استرجاع الأصل»." % (info["label"], n, done, total))
    if done < total:
        msg += "\n\nبعض النصوص لم تُترجم. اضغط «متابعة» على اللعبة في المكتبة لإكمالها."
    if info["engine"] in LIVE_ENGINES:
        msg = (msg + "\n\n" + live_tips(info)).rstrip()
    return done_result(proj, "✔ تم تعريب اللعبة!", msg)


def load_project(folder, cb=None):
    """يحمّل نصوص وترجمات لعبة سبق تعريبها لعرضها في المحرر (بدون ترجمة)."""
    cb = cb or Callbacks()
    info = detect_game(folder)
    proj = Project()
    if info["engine"] == "unity":
        keys, mem = unity_load(info)
        proj.files = [{"path": info["root"], "root": info["root"], "handler": None,
                       "entries": [(str(i), k) for i, k in enumerate(keys)]}]
        proj.memory = mem
    elif info["engine"] == "rm2k":
        _ext, keys, mem = rm2k_load(info)
        proj.files = [{"path": info["root"], "root": info["root"], "handler": None,
                       "entries": [(str(i), k) for i, k in enumerate(keys)]}]
        proj.memory = mem
    elif info["engine"] == "renpy":
        texts = renpy_extract(info["game_dir"])
        proj.files = [{"path": info["game_dir"], "root": info["root"], "handler": None,
                       "entries": [(str(i), t) for i, t in enumerate(texts)]}]
        proj.memory = renpy_load_memory(info)
    elif info["files"]:
        proj = prepare_in_place(info, cb.log)
    elif info["engine"] == "unreal":  # لا تُقرأ ملفاتها: نصوصها ما جمعته الترجمة أثناء اللعب
        keys, mem = ue_live_load(info["root"])
        if keys:
            proj.files = [{"path": info["root"], "root": info["root"], "handler": None,
                           "entries": [(str(i), k) for i, k in enumerate(keys)]}]
            proj.memory = mem
    if info["engine"] == "wolf":
        wolf_live_add(info, proj)
    return info, proj


AUTO_WRAP = {"artemis": 40, "rpgmaker": 40, "rgss": 36, "wolf": AUTO_WRAP_WOLF, "libgdx": 60, "love": 45, "rm2k": 36, "pgmmv": 40}  # طول السطر التقريبي في نافذة الحوار (حرف) لكل محرك


def cfg_wrap(cfg):
    """طول السطر العام: أقل من 12 حرفاً يعني قيمة تغيّرت بالخطأ، فنعاملها كـ «تلقائي»."""
    try:
        w = int(cfg.get("wrap") or 0)
    except (TypeError, ValueError):
        return 0
    return w if w >= 12 else 0


def game_wrap(info, cfg):
    """طول السطر لتقسيم النص العربي: اختيار اللعبة (‎-1‎ = بلا تقسيم) ← الإعداد العام ← تلقائي حسب المحرك."""
    e = lib_get(info.get("root", "")) or {}
    try:
        w = int(e.get("wrap") or 0)
    except (TypeError, ValueError):
        w = 0
    # أقل من 12 حرفاً ليس طول سطر حقيقياً (غالباً تغيّر بالخطأ بتمرير العجلة فوق الخانة): يقطع كل كلمة في سطر
    if w >= 12:
        return w
    if w < 0:
        return 0
    if int(cfg.get("wrap") or 0) >= 12:
        return int(cfg["wrap"])
    return AUTO_WRAP.get(info.get("engine"), 0) if cfg.get("auto_wrap", True) else 0


def game_mode(info):
    """طريقة معالجة العربي لهذه اللعبة: اختيار المستخدم إن وُجد، وإلا الافتراضي للمحرك."""
    e = lib_get(info.get("root", "")) or {}
    m = e.get("ar_mode")
    return m if m in MODES else (ENGINE_PRESETS[info["engine"]][1] or "reshape_reverse")


def save_project(info, proj, cfg, cb=None):
    """يحفظ تعديلات المحرر على اللعبة حسب نوع المحرك."""
    cb = cb or Callbacks()
    wrap, strip = game_wrap(info, cfg), bool(cfg.get("strip"))
    if info["engine"] == "renpy":
        renpy_install(info, proj.memory, cb.log)
    elif info["engine"] == "unity":
        unity_save(info, proj.memory, wrap, cb.log)
    elif info["engine"] == "rm2k":
        rm2k_save(info, proj.memory, wrap, cb.log)
    elif info["engine"] == "unreal" and proj.files and proj.files[0].get("handler") is None:
        ue_live_save(info["root"], proj.memory, cb.log)
    elif proj.in_place():
        finish_in_place(info, proj, game_mode(info), game_wrap(info, cfg), strip, cb.log)
    elif info["engine"] == "wolf" and proj.files:  # لم تُعرَّب ملفاتها: كل نصوصها من الترجمة أثناء اللعب
        _wl_save(info["root"], proj.memory)
        wolf_live_refresh(info["root"])
        return
    else:
        raise RuntimeError("لا توجد لعبة محددة للحفظ عليها")
    extra = {t for f in proj.files if f.get("handler") is None for _i, t in f["entries"]} if info["engine"] == "wolf" else ()
    srcs = [s for s in proj.sources() if s not in extra]  # العدد في المكتبة للملفات، كما حسبه التعريب
    lib_update(info, len(srcs), sum(1 for s in srcs if proj.memory.get(s)))


# ---------------- فحص سلامة التعريب ----------------
def _codes(s):
    # \\n[7] اسم ممثل قد يُكتب كلمةً في الترجمة (كلمات القرابة): ليس رمزاً مفقوداً
    return sorted(c for c in (m.group(0).lower() for m in TOKEN_RE.finditer(s or ""))
                  if not re.fullmatch(r"\\n\[\d+\]", c))


def verify_game(root, proj=None):
    """يفحص التعريب دون تشغيل اللعبة. يعيد قائمة (الحالة ok|warn|bad، الرسالة)."""
    out = []
    add = lambda st, msg: out.append((st, msg))  # noqa
    try:
        info = detect_game(root)
    except Exception as e:  # noqa
        return [("bad", "تعذر فحص مجلد اللعبة: %s" % e)]
    eng = info.get("engine")
    if proj is not None:
        srcs = proj.sources()
        miss = [x for x in srcs if not proj.memory.get(x)]
        if srcs:
            add("ok" if not miss else "warn",
                "كل النصوص مترجمة (%d)" % len(srcs) if not miss else
                "%d نص من %d لم يُترجم بعد (اضغط «متابعة التعريب»)" % (len(miss), len(srcs)))
        lost = [x for x in srcs if proj.memory.get(x) and _codes(x) != _codes(proj.memory[x])]
        if lost:
            add("warn", "%d ترجمة تختلف رموزها عن الأصل (ألوان أو متغيرات)، مثل: «%s»" % (len(lost), lost[0][:60]))
        elif srcs:
            add("ok", "رموز الألوان والمتغيرات سليمة في كل الترجمات")
    if eng == "rpgmaker":
        bad = []
        for p in info.get("files", []):
            try:
                json.load(open(p, encoding="utf-8-sig"))
            except Exception:  # noqa
                bad.append(os.path.basename(p))
        add("bad" if bad else "ok", ("ملفات بيانات تالفة: " + "، ".join(bad[:5])) if bad else
            "ملفات بيانات اللعبة سليمة (عددها %d)" % len(info.get("files", [])))
        bases = [os.path.dirname(d) for d in (info.get("data_dirs") or [info.get("data_dir") or ""])]
        fonts_ok = all(os.path.isfile(os.path.join(b, "fonts", ARABIC_FONT_NAME)) for b in bases)
        add("ok" if fonts_ok else "warn", "الخط العربي مثبت في اللعبة" if fonts_ok else
            "الخط العربي غير مثبت: قد تظهر مربعات بدل الحروف (أعد التعريب مع اتصال بالإنترنت)")
        if len(bases) > 1:
            add("ok", "عُرّبت كل نسخ بيانات اللعبة (%d نسخ)" % len(bases))
        for base in bases:
            if os.path.isfile(os.path.join(base, "js", "rmmz_core.js")):
                try:
                    reg = "Arabizer_NoAutoRTL" in open(os.path.join(base, "js", "plugins.js"), encoding="utf-8").read()
                except OSError:
                    reg = False
                ok = reg and os.path.isfile(os.path.join(base, "js", "plugins", "Arabizer_NoAutoRTL.js"))
                add("ok" if ok else "bad", "RPG Maker MZ: منع العكس المزدوج للعربية مفعّل" if ok else
                    "RPG Maker MZ: إضافة منع العكس غير مثبتة، سيظهر النص معكوساً (اضغط «متابعة التعريب / تحديث»)")
    elif eng == "renpy":
        g = info.get("game_dir")
        sp = os.path.join(g, "zz_arabizer.rpy") if g else ""
        if not sp or not os.path.isfile(sp):
            add("warn" if os.path.isfile(sp + ".off") else "bad",
                "التعريب موقوف مؤقتاً في هذه اللعبة" if os.path.isfile(sp + ".off") else "ملف التعريب غير موجود داخل اللعبة")
        else:
            t = open(sp, encoding="utf-8").read()
            add("ok" if ("Arabizer %s |" % VERSION) in t else "warn",
                "ملف التعريب داخل اللعبة محدَّث" if ("Arabizer %s |" % VERSION) in t else
                "ملف التعريب داخل اللعبة قديم (يتحدث تلقائياً عند فتح البرنامج)")
            errs = []
            for bl in re.findall(r"init -?\d+ python:\n((?:    .*\n|\n)+)", t):
                try:
                    import textwrap
                    compile(textwrap.dedent(bl), "zz_arabizer.rpy", "exec")
                except SyntaxError as e:
                    errs.append(str(e))
            add("bad" if errs else "ok", ("خطأ في ملف التعريب: " + errs[0]) if errs else "ملف التعريب سليم برمجياً")
            try:
                n = len(json.load(open(os.path.join(g, "arabizer_ar.json"), encoding="utf-8")))
                add("ok", "ملف الترجمات سليم (%d جملة)" % n)
            except Exception:  # noqa
                add("bad", "ملف الترجمات داخل اللعبة تالف أو مفقود")
            fonts = [f for f in ("arabizer_font.ttf", "arabizer_font_bold.ttf") if os.path.isfile(os.path.join(g, f))]
            add("ok" if fonts else "bad", "الخط العربي موجود داخل اللعبة" if fonts else "الخط العربي مفقود: ستظهر مربعات")
            r = renpy_crash_info(root, os.path.getmtime(sp))
            if r:
                ours, why = explain_renpy_error(r[1])
                add("bad" if ours else "warn", "آخر تشغيل انتهى بخطأ: " + why.split("\n")[0])
    elif eng == "unity":
        r_ = info.get("root")
        has = os.path.isdir(os.path.join(r_, "BepInEx"))
        idx = unity_assets_index(r_)
        if idx:
            add("ok", "التعريب مكتوب داخل ملفات اللعبة (%d ملف)" % len(idx.get("files") or {}))
        add("ok" if has else ("warn" if idx else "bad"),
            "إضافة الترجمة أثناء اللعب (BepInEx) مثبتة" if has else
            "الترجمة أثناء اللعب (BepInEx) غير مثبتة" + (" — يكفي التعريب داخل الملفات" if idx else ""))
        if has and os.name != "nt" and os.path.isfile(os.path.join(r_, "winhttp.dll")):
            add("ok", "إعداد تشغيل الإضافة عبر Wine موجود")
    left = len(drafts_load(root))
    if left:
        why = refine_halt_text(lib_get(root))
        add("warn", why + ". بقي %s بترجمة Google" % ar_n(left, "نص واحد", "نصان", "نصوص", "نصاً") if why else
            "%d نص بترجمة سريعة، والذكاء الاصطناعي يحسّنها في الخلفية" % left)
    return out


def verify_verdict(entry, items):
    """نتيجة الفحص: (none|ok|warn|bad، العنوان). none: لا تعريب في اللعبة أو لا شيء فُحص، فلا يُقال «سليم»."""
    if game_status(entry)[1] == "plain":
        return "none", "لم تُعرَّب هذه اللعبة بعد، فلا يوجد تعريب يُفحص"
    if entry.get("original"):
        return "none", "اللعبة الآن بلغتها الأصلية. اختر «بالعربية» ثم افحص التعريب"
    if not items:
        return "none", "لم أجد نصوصاً معرّبة أفحصها في هذه اللعبة"
    for st, t in (("bad", "وجدت مشكلة تحتاج إصلاحاً"), ("warn", "التعريب يعمل مع ملاحظات")):
        if any(x == st for x, _m in items):
            return st, t
    return "ok", "التعريب سليم ✔"


def verify_summary(items):
    icon = {"ok": "✔", "warn": "⚠", "bad": "✘"}
    return "\n".join("%s %s" % (icon.get(st, "•"), msg) for st, msg in items)


AI_KINDS = ("anthropic", "oai")


def cfg_for_provider(cfg, p):
    """نسخة من الإعدادات تستخدم خدمة p بمفتاحها ونموذجها المحفوظين."""
    snap = dict(cfg)
    snap["provider"] = p
    snap["api_key"] = ((cfg.get("keys") or {}).get(p) or "").strip()
    snap["model"] = ((cfg.get("models") or {}).get(p) or provider_spec(p).get("model", "") or "").strip()
    snap["base_url"] = ((cfg.get("bases") or {}).get(p) or provider_spec(p).get("base", "") or "").strip()
    return snap


def machine_translated(e, cfg):
    """تُرجمت اللعبة بخدمة ترجمة آلية (Google / Microsoft) ولم تُحسَّن بالذكاء الاصطناعي بعد؟"""
    if not e or not (e.get("done") or 0) or e.get("refined_with") or e.get("restored"):
        return False
    prov = e.get("tr_provider") or cfg.get("provider") or "google"
    return provider_spec(prov)["kind"] not in AI_KINDS


def ai_providers_ready(cfg):
    """خدمات الذكاء الاصطناعي التي لها مفتاح محفوظ (أو محلية مفعّلة)، الحالية أولاً."""
    out = []
    keys = cfg.get("keys") or {}
    for p, sp in PROVIDER_SPECS.items():
        if sp["kind"] not in AI_KINDS:
            continue
        if sp["key"] and not (keys.get(p) or "").strip():
            continue
        if not sp["key"] and p not in ("ollama", "lmstudio"):
            continue
        if not sp["key"] and cfg.get("provider") != p:
            continue  # المحلية فقط إن كانت هي المختارة (أي أنها مثبتة ومجرّبة)
        out.append(p)
    cur = cfg.get("provider")
    out.sort(key=lambda p: (p != cur, _ai_rank(cfg, p)))
    return out


# ترتيب الانتقال حين لا يغيّره اللاعب: ما فيه حصة مجانية، ثم المدفوعة، ثم المحلية
AI_FREE = ("gemini", "groq", "openrouter")
AI_ORDER = AI_FREE + ("cerebras", "deepseek", "mistral", "openai", "xai", "anthropic", "ollama", "lmstudio")


def _ai_rank(cfg, p):
    mine = [x for x in cfg.get("ai_order") or () if x in AI_ORDER]
    return (mine + [x for x in AI_ORDER if x not in mine]).index(p)


def refine_services(cfg, first):
    """خدمات التحسين بالترتيب: المختارة، ثم بقية خدمات اللاعب التي لم يستثنها (ai_order وai_skip في الإعدادات).
    من اختار نموذجاً على جهازه لا تُرسل نصوصه إلى خدمة على الإنترنت."""
    if first in SLOW_PROVIDERS:
        return [first]
    skip = set(cfg.get("ai_skip") or ()) | {first}
    ready = ai_providers_ready(cfg)
    ready.sort(key=lambda p: _ai_rank(cfg, p))  # بلا تقديم خدمة الإعدادات: قد تكون محلية
    return [first] + [p for p in ready if p not in skip]


def ai_reachable(p, cfg):
    """هل يرد خادم الخدمة الآن؟ أي رد، ولو رفضاً، يعني أن الإنترنت يعمل."""
    base = "https://api.anthropic.com/v1" if p == "anthropic" else cfg_for_provider(cfg, p)["base_url"].rstrip("/")
    try:
        _http_raw(base + "/models", timeout=8)
        return True
    except urllib.error.HTTPError:
        return True
    except Exception:  # noqa
        return False


def refine_game(root, cfg, cb, stop, chunk=40, save_every=100, down=None):
    """يحسّن الترجمات السريعة بالذكاء الاصطناعي على دفعات، ويحفظها في اللعبة كل فترة. يعيد عدد ما حُسّن.
    تعذرت الخدمة (رصيد، مفتاح، عطل) ← يكمل بالتالية (refine_services). تعذرت كلها ← يبقى الباقي في الانتظار،
    والسبب في refine_halt. جملة رفضها النموذج تُجرَّب في خدمتين غيره، إلا استثناء القاصرين.
    down: خدمات تعذرت مع ألعاب قبلها {الخدمة: السبب}، لا تُجرَّب، ويُضاف إليها ما تعذر الآن."""
    drafts = drafts_load(root)
    if not drafts:
        return 0
    quiet = Callbacks(log=lambda m: None, status=lambda m: None)
    info, proj = load_project(root, quiet)
    card_ensure(root, proj)
    have = set(proj.sources())
    # بترتيب ظهورها في اللعبة (لا أبجدياً): كل دفعة مقطع متصل، فيفهم النموذج السياق والمتكلم
    todo = [s for s in dict.fromkeys(proj.sources()) if s in drafts]
    mine = manual_load(root)
    drafts = (drafts & have) - set(mine)  # ما كتبه اللاعب بيده لا يُستبدل
    todo = [s for s in todo if s in drafts]
    ep = (lib_get(root) or {}).get("refine_provider")
    cur = ep or cfg.get("provider") or "ai"
    services = refine_services(cfg, cur)
    lib_set(root, refine_halt=None)
    trs = {}  # مترجم كل خدمة
    fails = {p: k for p, k in (down or {}).items() if p in services}  # الخدمات التي تعذرت وسببها
    alive = next((p for p in services if p not in fails), None)
    if alive and alive != cur:
        cur = alive
        cb.service(cur, "")
    done, by = 0, {}  # by: كم جملة حسّنتها كل خدمة
    cast = cast_learn(proj.memory)  # جنس كل شخصية من نصوص لعبتها: النموذج يخطئ فيه أيضاً
    fresh, refused = set(), set()  # وصلت ولم تُحفظ في اللعبة بعد / رفضها النموذج
    halted = not alive

    def ask(p, texts, patient):
        """يعيد (الترجمات، الأخطاء، سبب توقف الخدمة أو None)."""
        if p not in trs:
            trs[p] = make_translator(cfg_for_provider(cfg, p) if ep or p != services[0] else cfg, root)
        trs[p].patient = patient
        res, errs = trs[p].translate(texts, stop=stop)
        if res:
            by[p] = by.get(p, 0) + len(res)
        return res, errs, trs[p].halt

    def following(kind):
        """الخدمة التالية، أو None. انقطع الاتصال ← فقط إن كان خادمها يرد (وإلا فالإنترنت مقطوع: ننتظر)."""
        return next((p for p in services if p not in fails and p != cur
                     and (kind != "net" or ai_reachable(p, cfg))), None)

    def elsewhere(lines):
        """جمل رفضها النموذج: تُرسل وحدها إلى خدمتين غيره على الأكثر."""
        got, tried = {}, 0
        for p in services:
            if p == cur or p in fails:
                continue
            if not lines or tried == 2 or stop.is_set():
                break
            res, errs, halt = ask(p, lines, False)
            if halt:
                fails[p] = halt
            else:
                tried += 1
            got.update(res)
            minor = {s for s, e in errs if e == AI_MINOR}
            lines = [s for s in lines if s not in res and s not in minor]
        return got

    def save():
        proj.memory.update({s: t for s, t in manual_load(root).items() if s in have})  # وما كتبه أثناء التحسين
        save_project(info, proj, cfg, quiet)
        fresh.clear()
        drafts_save(root, drafts)
    for i in range(0, len(todo), chunk):
        if stop.is_set() or halted:
            break
        left, got, no = todo[i:i + chunk], {}, set()
        done += len(left)
        while left:
            res, errs, halt = ask(cur, left, True)
            got.update(res)
            why = dict(errs)
            no |= {s for s in left if why.get(s) == AI_MINOR}
            if stop.is_set():
                break
            if not halt:
                again = [s for s in left if why.get(s) == AI_REFUSED]
                found = elsewhere(again)
                got.update(found)
                # ما رُفض أو ضاعت رموزه يبقى بالترجمة السريعة، وما تعذر لعطل في الخدمة يبقى في الانتظار
                no |= set(again) - set(found)
                drafts -= {s for s in left if why.get(s) == TOKEN_LOST}
            left = [s for s in left if s in why and why[s] != TOKEN_LOST and s not in no and s not in got]
            if not left:
                break
            nxt = following(halt or "other")
            if nxt:
                fails[cur] = halt or "other"
                cb.service(nxt, refine_why(cur, fails[cur]))
                cur = nxt
                continue
            if halt:
                fails[cur], halted = halt, True
            break
        if stop.is_set() or _refine_blocked(root):
            break  # أُوقف أو أُزيل التعريب: لا نكتب شيئاً في ملفات اللعبة
        proj.memory.update({s: cast_fix(s, t, cast) for s, t in got.items()})
        fresh |= set(got)
        refused |= no
        drafts -= set(got) | no
        cb.progress(done, len(todo))
        if len(fresh) >= save_every and not _refine_blocked(root):
            save()
    improved = sum(by.values())
    if fresh and not stop.is_set() and not _refine_blocked(root):
        save()
    if _refine_blocked(root):
        return improved
    drafts |= fresh  # أُوقف قبل حفظها: تُعاد حين يكمل
    drafts_save(root, drafts)
    refused_mark(root, add=refused, drop=set(todo) - drafts - refused)
    some = (lib_get(root) or {}).get("refine_some")  # كم حسّنت كل خدمة، من كل المرات (True: من إصدار سابق)
    if improved:
        old = some if isinstance(some, dict) else {}
        some = {p: old.get(p, 0) + by.get(p, 0) for p in list(old) + [x for x in by if x not in old]}
        lib_set(root, refine_some=some)
    if down is not None:  # الرفض يخص نصوص هذه اللعبة، لا الخدمة
        down.update({p: k for p, k in fails.items() if k != "refused"})
    if drafts and not stop.is_set():
        fails.setdefault(cur, "other")
        lib_set(root, refine_halt=_halt_record(fails))
    if not drafts:
        best = max(some, key=some.get) if isinstance(some, dict) and some else cur
        lib_set(root, refine_provider=None, refine_some=None, **({"refined_with": best} if some else {}))
    return improved


def _halt_record(fails):
    """سبب التوقف: الأقرب للزوال أولاً (عطل مؤقت، ثم رصيد أو مفتاح، ثم رفض)، فعليه يُبنى وقت إعادة المحاولة."""
    rank = {"balance": 1, "key": 1, "refused": 2}
    p = min(fails, key=lambda x: rank.get(fails[x], 0))
    rec = {"kind": fails[p], "provider": p}
    if len(fails) > 1:
        rec["all"] = [[x, k] for x, k in fails.items()]
    return rec


REFINE_HALT_WHY = {"balance": "نفد رصيد %s أو حصته", "key": "مفتاح %s لا يعمل", "rate": "ضغط على خدمة %s",
                   "net": "تعذر الاتصال بخدمة %s", "refused": "%s لا يقبل ترجمة نصوص هذه اللعبة"}


def refine_why(p, kind):
    """«نفد رصيد DeepSeek أو حصته»."""
    name = provider_spec(p)["name"] if p in PROVIDER_SPECS else "الذكاء الاصطناعي"
    return REFINE_HALT_WHY.get(kind, "عطل في خدمة %s") % name


def refine_halt_text(e):
    """«توقف التحسين: نفد رصيد DeepSeek أو حصته، ومفتاح OpenAI لا يعمل»، أو "" إن لم يتوقف."""
    h = (e or {}).get("refine_halt") or {}
    if not h:
        return ""
    return "توقف التحسين: " + "، و".join(refine_why(p, k) for p, k in h.get("all") or [(h.get("provider"), h.get("kind"))])


def _refine_blocked(root):
    """لا يُحسَّن ولا يُكتب في لعبة أُزيل تعريبها."""
    e = lib_get(root) or {}
    return bool(e.get("restored") or e.get("original"))


