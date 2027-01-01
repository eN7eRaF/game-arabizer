# @arabizer-part indent=0
# ================= البيئة الأساسية الجاهزة لألعاب ويندوز (المشغّل المدمج) =================
# طلب المستخدم (2026-12-25): «نوفر كل ما تحتاجه الألعاب من بيئة مسبقاً فنتجنب المشاكل». كانت كل لعبة جديدة تبدأ ببيئة
# Wine فارغة، ثم تطلب مكونات ويندوز قبل أول تشغيل (Blazing Aries: تحميل ثم «الملفات غير متطابقة»). الآن تُبنى بيئة
# أساسية مرة في الخلفية بالمكونات الآمنة الشائعة، وكل لعبة جديدة تبدأ بنسخة منها (على الماك نسخة APFS فورية بلا مساحة).
# الخطرة لا تدخلها: ‎.NET Framework الأصلي يكسر ما يعمل بـ Wine Mono، وDirectMusic/XAudio الأصلي يُسكت ألعاباً — تبقى
# عند الطلب للعبة التي تحتاجها وحدها (wine_package_needs).
WINE_BASE_VER = 1  # يُرفع حين تتغير مكونات البيئة الأساسية فتُبنى من جديد (بيئات الألعاب الموجودة لا تُمس)
WINE_BASE_PKGS = ("vcrun2022", "d3dx9", "d3dx10", "d3dx11", "d3dcompiler_43", "gmdls")


def wine_base_dir():
    return os.path.join(CACHE_DIR, "wine-games", "_base")


def _wine_base_key(wine):
    """البيئة تخص نسخة Wine التي بنتها: تحديث Wine يعني بناءها من جديد."""
    try:
        mt = int(os.path.getmtime(os.path.realpath(wine)))
    except OSError:
        mt = 0
    return "%d|%s|%d" % (WINE_BASE_VER, os.path.realpath(wine), mt)


def _wine_base_info(d):
    try:
        with open(os.path.join(d, "base.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def wine_base_ready(wine):
    """مجلد البيئة الأساسية إن كانت جاهزة لهذا الـ Wine، وإلا None."""
    d = wine_base_dir()
    if wine and os.path.isfile(os.path.join(d, "system.reg")) and _wine_base_info(d).get("key") == _wine_base_key(wine):
        return d
    return None


def wine_base_build(wine, progress=None, step=print):
    """يبني البيئة الأساسية في مجلد مؤقت ثم ينقلها مكانها (لا تُستعمل نصف جاهزة). فشل مكوّن لا يوقف البقية."""
    import shutil
    d = wine_base_dir()
    tmp = d + ".tmp"
    shutil.rmtree(tmp, True)
    os.makedirs(tmp)
    env = _wine_env_for(tmp)
    step("⏳ تجهيز بيئة ألعاب Windows الأساسية (مرة واحدة)...")
    _run([wine, "wineboot", "-i"], 900, env)
    if not os.path.isfile(os.path.join(tmp, "system.reg")):
        shutil.rmtree(tmp, True)
        raise RuntimeError("تعذر تجهيز بيئة Wine الأساسية")
    wine_copy_fonts(tmp)
    ok, failed = [], {}
    for n in WINE_BASE_PKGS:
        try:
            wine_install_packages(wine, tmp, [n], progress, step)
            ok.append(n)
        except Exception as ex:  # noqa — مكوّن واحد لا يوقف البيئة؛ تطلبه اللعبة التي تحتاجه كالعادة
            failed[n] = str(ex)[:300]
    _run([os.path.join(os.path.dirname(wine), "wineserver"), "-w"], 300, env)
    with open(os.path.join(tmp, "base.json"), "w", encoding="utf-8") as f:
        json.dump({"key": _wine_base_key(wine), "ok": ok, "failed": failed, "built": int(time.time())}, f,
                  ensure_ascii=False)
    shutil.rmtree(d, True)
    os.replace(tmp, d)
    return {"ok": ok, "failed": failed}


def tree_clone(src, dst):
    """نسخة من مجلد بيئة إلى dst (يُستبدل إن وُجد). الاختصارات تبقى اختصارات: تشير إلى مستندات اللاعب الحقيقية.
    على ماك نسخة فورية تشارك الكتل مع الأصل حتى تتغير (clonefile)، وعلى غيره تُفحص المساحة قبل البدء."""
    import shutil
    import subprocess
    shutil.rmtree(dst, True)
    if sys.platform == "darwin":
        try:
            if subprocess.run(["/bin/cp", "-cR", src, dst], capture_output=True, timeout=300).returncode == 0:
                return
        except (OSError, subprocess.SubprocessError):
            pass
        shutil.rmtree(dst, True)
    free, need = disk_free(os.path.dirname(dst)), dir_size(src)
    if free is not None and free < need:
        raise OSError(28, "لا توجد مساحة كافية (تحتاج %s، المتاح %s)" % (fmt_size(need), fmt_size(free)))
    shutil.copytree(src, dst, symlinks=True)


def wine_seed_prefix(prefix, wine):
    """بيئة لعبة جديدة تبدأ بنسخة من البيئة الأساسية. True إن نُسخت؛ بيئة موجودة لا تُمس أبداً (حفظ اللعبة فيها).
    لعبة عادت ولها حفظ محفوظ: يرجع إلى البيئة قبل أن تصير في مكانها، فلا تُشغَّل بدونه (وإن تعذر: SaveError)."""
    import shutil
    if os.path.exists(os.path.join(prefix, "system.reg")):
        return False
    base, saved = wine_base_ready(wine), env_saved_for(prefix)
    if not base and not saved:
        return False
    os.makedirs(os.path.dirname(prefix), exist_ok=True)
    tmp = prefix + ".seed"
    try:
        if base:
            tree_clone(base, tmp)
        else:
            shutil.rmtree(tmp, True)
            os.makedirs(tmp)
            _run([wine, "wineboot", "-i"], 900, _wine_env_for(tmp))
            _run([os.path.join(os.path.dirname(wine), "wineserver"), "-w"], 300, _wine_env_for(tmp))
        if saved:
            env_save_in(tmp, saved)
    except Exception as ex:
        shutil.rmtree(tmp, True)
        if saved and not isinstance(ex, SaveError):
            raise SaveError("تعذر تجهيز بيئة اللعبة لإرجاع حفظها السابق، فلم تُشغَّل حتى لا تبدأ من الصفر. حفظها سليم في \u2068%s\u2069. السبب: %s" % (
                saved, ex)) from ex
        raise
    try:
        os.remove(os.path.join(tmp, "base.json"))
    except OSError:
        pass
    if os.path.isdir(prefix):  # مجلد فارغ أنشأه شيء آخر (بلا system.reg): يُستبدل
        shutil.rmtree(prefix, True)
    os.replace(tmp, prefix)
    if saved:
        env_saved_done(saved, prefix)
    return bool(base)


def wine_base_due(wine):
    """هل نبني البيئة الأساسية الآن؟ (ماك، غير جاهزة، ولم تفشل في آخر 24 ساعة)."""
    if sys.platform != "darwin" or not wine or wine_base_ready(wine):
        return False
    try:
        with open(os.path.join(CACHE_DIR, "wine-games", "_base_fail.json"), encoding="utf-8") as f:
            fail = json.load(f)
        if fail.get("key") == _wine_base_key(wine) and time.time() - fail.get("t", 0) < 24 * 3600:
            return False
    except (OSError, ValueError):
        pass
    return True


def wine_base_mark_failed(wine, err):
    os.makedirs(os.path.join(CACHE_DIR, "wine-games"), exist_ok=True)
    with open(os.path.join(CACHE_DIR, "wine-games", "_base_fail.json"), "w", encoding="utf-8") as f:
        json.dump({"key": _wine_base_key(wine), "t": time.time(), "err": str(err)[:300]}, f, ensure_ascii=False)
