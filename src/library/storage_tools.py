# @arabizer-part indent=0
# ================= التخزين: أدوات التشغيل. أي إصدار لا تحتاجه لعبة، وحذف القديم حين يحل الأحدث محله =================
# من يحتاج ماذا يُسأل عنه find_launch نفسه الذي يشغّل اللعبة، فلا قائمة ثانية تختلف عنه. كل ما هنا يعود بالتنزيل.
# الأداة: (اسمها، أنواع التشغيل التي تستعملها، هل لكل لعبة إصدارها). أداة جديدة = سطر هنا.
STORAGE_TOOLS = {
    "renpy_sdk": ("Ren'Py", ("renpy_sdk",), True),
    "godot": ("Godot", ("godot",), True),
    "electron": ("Electron", ("electron",), True),
    "love": ("LÖVE", ("love",), True),
    "nwjs": ("NW.js", ("nwjs", "qnav"), False),
    "qnav": ("محرك QSP", ("qnav",), False),
    "qspider": ("qSpider", ("qspider",), False),
    "mkxpz": ("mkxp-z", ("mkxpz",), False),
    "java": ("Java", ("java",), False),
    "wine-alt": ("Wine البديل", ("wine-alt",), False),
    "graphics": ("طرق الرسوميات", None, False),  # None: أي لعبة قد تحتاج الحالي منها، والقديم وحده لا يلزم
    "dxvk": ("DXVK", None, False),
}
TOOL_FRESH = 3600  # أداة نزلت للتو: لعبتها لم تُشغَّل بعد


def tool_root(tool):
    return os.path.join(CACHE_DIR, tool)


def tools_remove_dir():
    return os.path.join(CACHE_DIR, "removing")  # يُنقل إليه المجلد قبل حذفه: أداة ناقصة أسوأ من غائبة


def tool_current(tool):
    """أسماء المجلدات المستعملة الآن من أداة لها إصدار واحد (الباقي حلّ محله أحدث)، أو None إن لم يكن لمجلداتها إصدارات."""
    if tool == "nwjs":
        exe = find_nwjs()
        return {os.path.relpath(exe, tool_root(tool)).split(os.sep)[0]} if exe else set()
    if tool == "qnav":
        return {os.path.basename(qnav_engine_dir())}
    if tool == "dxvk":
        return {os.path.basename(dxvk_dir())}
    if tool == "graphics":
        return {os.path.basename(graphics_dir(s)) for s in GRAPHICS_STACKS}
    return None


def tools_in_use(stop=None):
    """({(نوع التشغيل، الإصدار أو None)}، {أدوات لا نعرف من يحتاجها}). لعبة على قرص غير موصول لا تُفحص، فما قد تحتاجه يبقى."""
    used, unsure = set(), set()
    lib = lib_load()
    if not lib:  # مكتبة فارغة أو تالفة: لا نعرف ألعابه
        return used, set(STORAGE_TOOLS)
    for e in lib:
        storage_breathe(stop)
        if stop is not None and stop():
            return used, set(STORAGE_TOOLS)
        p = e.get("path") or ""
        if launch_profile(e).get("wine") == "alt":
            used.add(("wine-alt", None))
        if not p or not os.path.isdir(p):
            if p and not os.path.isdir(os.path.dirname(p)):
                unsure |= {"renpy_sdk"} if e.get("engine") == "renpy" else set(STORAGE_TOOLS) - {"renpy_sdk"}
            continue
        if os.path.isfile(os.path.join(p, "run_bepinex.sh")):  # تشغّله إضافته، وfind_launch يكتب لها ملفاً
            continue
        try:
            how = find_launch(e) or {}
        except Exception:  # noqa — لعبة لا تُقرأ: لا نحكم على أداتها
            unsure |= set(STORAGE_TOOLS)
            continue
        used.add((how.get("kind"), how.get("ver")))
    return used, unsure


def _tool_dirs(tool):
    """مجلدات الأداة: [(اسم المجلد، مساره)]. أداة بلا إصدارات مجلد واحد هو جذرها."""
    root = tool_root(tool)
    if not os.path.isdir(root) or os.path.islink(root):
        return []
    if not STORAGE_TOOLS[tool][2] and tool_current(tool) is None:
        return [("", root)]
    return [(n, p) for n, p in ((n, os.path.join(root, n)) for n in sorted(os.listdir(root))) if os.path.isdir(p) and not os.path.islink(p)]


def tools_unused(stop=None):
    """مجلدات أدوات لا تحتاجها لعبة الآن: [(الأداة، الإصدار أو ""، المسار)]."""
    used, unsure = tools_in_use(stop)
    kinds, out = {k for k, _v in used}, []
    for tool, (_title, by, versions) in STORAGE_TOOLS.items():
        now = tool_current(tool)
        for n, p in _tool_dirs(tool):
            try:
                if time.time() - os.path.getmtime(p) < TOOL_FRESH:
                    continue
            except OSError:
                continue
            if tool == "electron" and sys.platform == "darwin" and os.path.isfile(os.path.join(p, "version")) \
                    and not os.path.isdir(os.path.join(p, "Electron.app")):
                continue  # علامة أن macOS حجب هذا الإصدار (electron_runtime_version)
            if n.endswith(".tmp") or now is not None and n not in now:
                out.append((tool, "", p))  # فكٌّ لم يكتمل، أو إصدار حلّ محله الأحدث
            elif by is not None and tool not in unsure and (
                    not any((k, n) in used for k in by) if versions else not kinds & set(by)):
                out.append((tool, n if versions else "", p))
    return out


def storage_tool_items(stop=None):
    """بنود الصفحة: بند لكل أداة بإصداراتها غير اللازمة."""
    by, sizes = {}, {}
    for tool, ver, p in tools_unused(stop):
        sizes[p] = disk_freed(disk_rows(p, stop))
        if sizes[p]:
            by.setdefault(tool, []).append((ver, p))
    out = []
    for tool, got in by.items():
        vers = [v for v, _p in got if v]
        name = "\u2068%s\u2069" % " ".join([STORAGE_TOOLS[tool][0]] + vers[:1]) + "".join(" و\u2068%s\u2069" % v for v in vers[1:])
        now = tool_current(tool)
        if now is not None and not any(os.path.basename(p) in now for _v, p in got):
            why = "إصدار قديم حلّ محله الأحدث"
        else:
            why = "لا لعبة في مكتبتك تحتاج" + (" هذه الإصدارات" if len(vers) > 1 else " هذا الإصدار" if vers else "ه")
        out.append({"id": "tools:" + tool, "kind": "tools", "name": name, "why": why + ". يعود بالتنزيل إن احتاجته لعبة",
                    "size": sum(sizes[p] for _v, p in got), "safe": True, "paths": [p for _v, p in got]})
    return out


def storage_drop_dir(d):
    """يحذف مجلداً كاملاً أو يتركه كاملاً: يُنقل أولاً بعيداً عن مكانه، فلا تبقى أداة ناقصة تظنها اللعبة جاهزة."""
    import shutil
    import tempfile
    try:
        os.makedirs(tools_remove_dir(), exist_ok=True)
        gone = tempfile.mkdtemp(dir=tools_remove_dir())
        os.replace(d, os.path.join(gone, os.path.basename(d)))
    except OSError:  # Windows: ملف منها مفتوح
        return False
    shutil.rmtree(gone, ignore_errors=True)
    return True


def tool_updated(tool):
    """بعد تثبيت إصدار أحدث من أداة لها إصدار واحد: يُحذف القديم. لا وقت اللعب، فقد تكون اللعبة عليه؛ يبقى بنداً في الصفحة."""
    if STORAGE_HOLD[0] is not None and STORAGE_HOLD[0]():
        return
    now = tool_current(tool)
    for n, p in _tool_dirs(tool) if now else []:
        if n not in now and not n.endswith(".tmp"):
            storage_drop_dir(p)
