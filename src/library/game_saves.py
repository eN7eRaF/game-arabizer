# @arabizer-part indent=0
# ================= حفظ الألعاب خارج مجلداتها: لمن هو، وكيف يرجع حين تعود اللعبة =================
# ملف المتصفح (nwjs_profiles) مسمّى ببصمة مسار اللعبة، فلا يُعرف صاحبه بعد إزالتها. بطاقة صغيرة داخله تحفظ اسمها ومفتاحها.
SAVE_OWNER = "arabizer-game.json"
# ما يبنيه Chromium من جديد: لا حفظ فيه. الحفظ في Local Storage وIndexedDB وFile System وlocalforage وما لا نعرفه، ولا يُمس
PROFILE_TEMP = ("Cache", "Code Cache", "GPUCache", "Media Cache", "ShaderCache", "GrShaderCache", "GraphiteDawnCache", "DawnCache",
                "DawnGraphiteCache", "DawnWebGPUCache", "Crashpad", "BrowserMetrics", "Safe Browsing", "component_crx_cache",
                "extensions_crx_cache", "optimization_guide_model_store", "segmentation_platform", "Subresource Filter")


def profiles_dir():
    return os.path.join(CACHE_DIR, "nwjs_profiles")


def profile_temp_dirs(only=None):
    """مجلدات المؤقت داخل ملفات المتصفح للألعاب، في أماكنها المعروفة وحدها: لعبة قد تسمّي مجلد حفظها «Cache» في مكان آخر."""
    import glob
    out = []
    for p in [only] if only else glob.glob(os.path.join(glob.escape(profiles_dir()), "*")):
        root = glob.escape(p)
        for at in (root, os.path.join(root, "Default"), os.path.join(root, "Default", "Storage", "ext", "*", "*")):
            for d in glob.glob(at):
                if not os.path.islink(d):
                    out += [os.path.join(d, n) for n in PROFILE_TEMP
                            if os.path.isdir(os.path.join(d, n)) and not os.path.islink(os.path.join(d, n))]
    return out


def save_owner(d):
    """صاحب مجلد الحفظ: {"path"، "name"، "key"} أو None."""
    try:
        with open(os.path.join(d, SAVE_OWNER), encoding="utf-8") as f:
            m = json.load(f)
        return m if isinstance(m, dict) and m.get("key") and m.get("path") else None
    except (OSError, ValueError):
        return None


def save_owner_set(d, root):
    """يكتب صاحب المجلد. root: مجلد اللعبة في المكتبة."""
    root = os.path.abspath(root)
    m = {"path": root, "name": (lib_get(root) or {}).get("name") or game_name(root), "key": tr_game_key(root)}
    if save_owner(d) != m:
        try:
            _write_text(os.path.join(d, SAVE_OWNER), json.dumps(m, ensure_ascii=False))
        except OSError as ex:
            _diag("save owner %s: %r" % (d, ex))


def lib_game_of(path):
    """مجلد اللعبة في المكتبة الذي فيه هذا المسار (مجلد www مثلاً)، أو المسار نفسه."""
    p = os.path.abspath(path)
    got = [os.path.abspath(e["path"]) for e in lib_load() if e.get("path")]
    return max((g for g in got if p == g or p.startswith(g + os.sep)), key=len, default=p)


def saves_mark(root):
    """قبل إزالة لعبة: ملف متصفحها وبيئتها يُعرفان بعدها."""
    name = _keyed_renamer(os.path.abspath(root), os.path.abspath(root))
    for d in [profiles_dir()] + env_roots():
        for n in os.listdir(d) if os.path.isdir(d) else []:
            if name(n):
                save_owner_set(os.path.join(d, n), root)


def profile_open(prof, app_dir):
    """قبل تشغيل لعبة بملف متصفحها: إن كانت جديدة هنا ولها ملف باقٍ من مجلد أُزيل، يُنسخ حفظها منه. ملف فيه شيء لا يُمس.
    يعيد مسار المصدر أو None."""
    import shutil
    root, src = lib_game_of(app_dir), None
    if not os.path.isdir(prof) or not os.listdir(prof):
        key, got = tr_game_key(root), []
        for n in os.listdir(profiles_dir()) if key != "game" and os.path.isdir(profiles_dir()) else []:
            d = os.path.join(profiles_dir(), n)
            m = save_owner(d)
            if m and d != prof and m["key"] == key and not os.path.exists(m["path"]) \
                    and n.startswith("qnav_") == os.path.basename(prof).startswith("qnav_"):
                got.append((os.path.getmtime(d), d))
        if got:
            src, tmp = max(got)[1], prof + ".copy"
            try:
                shutil.rmtree(tmp, ignore_errors=True)
                tree_clone(src, tmp)
                if os.path.isdir(prof):
                    os.rmdir(prof)
                os.replace(tmp, prof)
            except (OSError, shutil.Error) as ex:
                shutil.rmtree(tmp, ignore_errors=True)
                _diag("profile return: %r" % ex)
                src = None
    os.makedirs(prof, exist_ok=True)
    save_owner_set(prof, root)
    return src
