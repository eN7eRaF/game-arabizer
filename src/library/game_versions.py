# @arabizer-part indent=0
# ---------------- تحديث الألعاب: النسخة الجديدة بجانب القديمة، وكلاهما إصدار لبطاقة واحدة ----------------
# زر «تحديث» في صفحة اللعبة ينزّل النسخة الجديدة إلى مجلد جديد (لا تُلمس القديمة)، ثم يجعل المجلدين إصدارين
# لبطاقة واحدة في المكتبة (مثل الألعاب ذات الأجزاء)، وينقل الحفظ وإعدادات التشغيل، ويعرّب الجديد فقط
# (الترجمات السابقة تنتقل بـ tr_local_carry)، ثم يسأل المستخدم: حذف القديمة أم إبقاؤها.

# مجلدات الحفظ داخل مجلد اللعبة (RPG Maker، Ren'Py، WOLF، Unity، …): تُنسخ للنسخة الجديدة دون الكتابة فوق شيء
GAME_SAVE_DIRS = ("save", "Save", "saves", "Saves", "www/save", "game/saves", "SaveData", "UserData")
# إعدادات تخص اللعبة لا النسخة: تنتقل للنسخة الجديدة
GAME_VERSION_KEEP = ("cover", "page_url", "source", "runner", "runner_app", "proton", "native", "launch", "launch_props", "live_tr",
                     "screen_tr", "tr_provider", "refine_on", "refine_provider", "ar_mode", "wrap", "name_user",
                     "actor_words", "media_extra", "media_hidden", "tmp_font", "store_id")


def upd_f95_thread(url):
    """رقم موضوع F95zone من رابط صفحة اللعبة (threads/name.12345/) أو None."""
    m = re.search(r"f95zone\.to/threads/(?:[^/]*\.)?(\d+)", url or "")
    return m.group(1) if m else None


def f95_lib_game(tid):
    """مسار لعبة المكتبة التي جاءت من موضوع F95zone هذا، أو None."""
    ents = lib_load() or []
    for e in (ents.values() if isinstance(ents, dict) else ents):
        if isinstance(e, dict) and tid and upd_f95_thread(e.get("page_url")) == str(tid) and os.path.isdir(e.get("path") or ""):
            return e["path"]
    return None


def f95_lib_threads():
    ents = lib_load() or []
    return sorted({t for e in (ents.values() if isinstance(ents, dict) else ents) if isinstance(e, dict)
                   for t in [upd_f95_thread(e.get("page_url"))] if t})


def game_update_source(entry):
    """من أين تُنزَّل النسخة الجديدة: "f95" (المتجر المدمج)، "itch" (المتصفح ثم يُلتقط الملف)، أو None."""
    url = (entry or {}).get("page_url") or ""
    if upd_f95_thread(url):
        return "f95"
    if ".itch.io/" in url:
        return "itch"
    return None


def game_update_key(entry, ver):
    """مفتاح تنزيل خاص بهذه النسخة (مجلد جديد بجانب القديم، لا فوقه)."""
    import hashlib
    tid = upd_f95_thread(entry.get("page_url"))
    base = ("f95:" + tid) if tid else "itchupd:" + hashlib.md5(os.path.abspath(entry["path"]).encode("utf-8")).hexdigest()[:10]
    return "%s@%s" % (base, ver)


def game_versions_base_name(entry):
    """اسم اللعبة بلا رقم الإصدار (عنوان البطاقة التي تجمع الإصدارات)."""
    n = (entry or {}).get("group_name") or (entry or {}).get("name") or game_name(entry["path"])
    n = re.sub(r"(?i)[\s_\-—]*[\[(]?\s*(?:ver(?:sion)?\.?|v)\s*\d+(?:\.\d+)+[a-z]?\s*[\])]?", " ", n)
    return re.sub(r"\s{2,}", " ", n).strip(" -—_") or n


def copy_game_saves(old, new, log=print):
    """ينسخ ملفات الحفظ من مجلد النسخة القديمة للجديدة؛ لا يكتب فوق ملف موجود. يعيد عدد الملفات."""
    import shutil
    n = 0
    for rel in GAME_SAVE_DIRS:
        src = os.path.join(old, *rel.split("/"))
        if not os.path.isdir(src):
            continue
        dst = os.path.join(new, *rel.split("/"))
        for dp, _ds, fs in os.walk(src):
            for f in fs:
                s = os.path.join(dp, f)
                d = os.path.join(dst, os.path.relpath(s, src))
                if os.path.islink(s) or os.path.exists(d):
                    continue
                try:
                    os.makedirs(os.path.dirname(d), exist_ok=True)
                    shutil.copy2(s, d)
                    n += 1
                except OSError as ex:
                    log("تعذر نسخ الحفظ %s: %s" % (f, ex))
    # ألعاب RPG Maker بـ NW.js: بعضها يحفظ في ملف تعريف NW.js الخاص بمجلدها
    try:
        import hashlib
        o_rd, n_rd = rpgm_app_dir(old), rpgm_app_dir(new)
        if o_rd and n_rd:
            prof = os.path.join(CACHE_DIR, "nwjs_profiles")
            po = os.path.join(prof, hashlib.md5(os.path.abspath(o_rd).encode("utf-8")).hexdigest()[:12])
            pn = os.path.join(prof, hashlib.md5(os.path.abspath(n_rd).encode("utf-8")).hexdigest()[:12])
            if os.path.isdir(po) and not os.path.exists(pn):
                shutil.copytree(po, pn, symlinks=True)
                n += 1
    except Exception as ex:  # noqa
        log("تعذر نسخ ملف تعريف NW.js: %s" % ex)
    return n


def game_version_adopt(old, new, ver, log=print, failed=None):
    """النسخة الجديدة (new) صارت مثبتة: المجلدان إصداران لبطاقة واحدة، والجديد هو المختار للعب.
    مجلد التنزيل الجديد يُضاف للمكتبة إن لم يكن فيها (بمجلد محتوى اللعبة الذي يكتشفه المحرك).
    يعيد (عدد ما نُسخ من ملفات الحفظ وبيئاتها، مسار الإصدار الجديد في المكتبة). failed: قائمة تُملأ بأسباب ما تعذر نسخه."""
    items = lib_load()
    if not any(os.path.abspath(x.get("path", "")) == os.path.abspath(old) for x in items):
        raise RuntimeError("النسخة القديمة ليست في المكتبة")
    info = {}
    known = any(os.path.abspath(x.get("path", "")) == os.path.abspath(new) for x in items)
    for _ in range(0 if known else 3):  # الأرشيف قد يحوي مجلد اللعبة داخل مجلد: ننزل ما دام فيه مجلد واحد فقط
        if not os.path.isdir(new):
            break
        try:
            info = detect_game(new)
        except Exception:  # noqa
            info = {}
        if info.get("engine") and info.get("engine") != "custom":
            new = os.path.abspath(info.get("root") or new)
            break
        subs = [d for d in os.listdir(new) if os.path.isdir(os.path.join(new, d))
                and not d.startswith((".", "_download", "__MACOSX"))]
        files = [f for f in os.listdir(new) if os.path.isfile(os.path.join(new, f)) and not f.startswith(".")]
        if len(subs) != 1 or files:
            break
        new = os.path.join(new, subs[0])
    path = _version_adopt_lib(old, new, ver, info)  # الفحص قبلها ونسخ الحفظ بعدها: قد يطولان
    n, bad = copy_game_envs(old, new, log)
    if failed is not None:
        failed.extend(bad)
    return n + copy_game_saves(old, new, log), path


@_lib_step
def _version_adopt_lib(old, new, ver, info):
    """قسم المكتبة من game_version_adopt. يعيد مسار الإصدار الجديد فيها."""
    import hashlib
    items = lib_load()
    eo = next((x for x in items if os.path.abspath(x.get("path", "")) == os.path.abspath(old)), None)
    if eo is None:
        raise RuntimeError("النسخة القديمة ليست في المكتبة")
    en = next((x for x in items if os.path.abspath(x.get("path", "")) == os.path.abspath(new)), None)
    if en is None:
        if not os.path.isdir(new):
            raise RuntimeError("لم أجد مجلد النسخة الجديدة")
        en = {"path": os.path.abspath(new), "engine": info.get("engine") or eo.get("engine"),
              "label": info.get("label") or eo.get("label", ""), "total": 0, "done": 0, "added": time.time(),
              "source": eo.get("source")}
        items.insert(0, en)
    if eo.get("group_kind") == "versions" and eo.get("group"):
        gid = eo["group"]
    else:
        gid = "ver:" + hashlib.md5(os.path.abspath(old).encode("utf-8")).hexdigest()[:10]
    gname = game_versions_base_name(eo)
    for x in items:
        if x.get("group") == gid or x is eo or x is en:
            x.update(group=gid, group_kind="versions", group_name=gname, ver_current=False)
    eo.setdefault("ver_label", installed_version(eo) or "?")
    eo.update(new_ver=None, upd_key=None, upd_to=None)
    for k in GAME_VERSION_KEEP:
        if eo.get(k) is not None and en.get(k) is None:
            en[k] = eo[k]
    en.update(ver_label=ver, inst_ver=ver, ver_current=True, new_ver=None, ver_chk=time.time(), installed_at=time.time(),
              name=eo.get("name") or gname, playtime=eo.get("playtime") or 0, last_played=eo.get("last_played"))
    lib_save(items)
    return en["path"]


@_lib_step
def game_version_select(path):
    """يجعل هذا الإصدار هو المختار للعب (والظاهر في بطاقة المكتبة)."""
    items = lib_load()
    me = next((x for x in items if os.path.abspath(x.get("path", "")) == os.path.abspath(path)), None)
    if not me or me.get("group_kind") != "versions":
        return
    for x in items:
        if x.get("group") == me.get("group"):
            x["ver_current"] = x is me
    lib_save(items)


def game_versions_old(entry):
    """إصدارات اللعبة غير المختارة للعب (يمكن حذفها)."""
    if (entry or {}).get("group_kind") != "versions":
        return []
    return [x for x in lib_group_members(entry) if not x.get("ver_current")]
