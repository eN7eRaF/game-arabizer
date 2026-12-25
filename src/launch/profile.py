# @arabizer-part indent=0
# ---------------- ملف تشغيل لكل لعبة ----------------
# entry["launch_props"] = {  ("launch" مستعمل من قبل: "direct")
#   "auto": ما اختاره البرنامج ونجح، "user": ما غيّره اللاعب بيده، "history": آخر المحاولات}.
# الترتيب: LAUNCH_DEFAULTS ثم auto ثم user. "auto" قيمة: «البرنامج يختار».

LAUNCH_DEFAULTS = {"graphics": "auto", "msync": "auto", "hud": False, "fps_limit": 0, "dll_overrides": {}, "env": {},
                   "args": "", "wine": "auto", "windows_version": "auto"}
LAUNCH_HISTORY_MAX = 10


def launch_profile(entry):
    """إعدادات تشغيل اللعبة بعد الدمج. يقرأ المفاتيح القديمة (wine_alt) ولا يعدّل المدخل."""
    e = entry or {}
    out = json.loads(json.dumps(LAUNCH_DEFAULTS))
    if e.get("wine_alt"):
        out["wine"] = "alt"
    lc = e.get("launch_props") or {}
    for scope in ("auto", "trial", "user"):  # trial: بديل يُجرَّب الآن، يصير auto فقط إن نجح
        for k, v in (lc.get(scope) or {}).items():
            if k in out and v != "auto":
                out[k] = v
    user = sorted(k for k in (lc.get("user") or {}) if k in out)
    if user:
        out["_user"] = user  # ما اختاره اللاعب بيده: لا يستبدله البرنامج أبداً (graphics_pick وnext_graphics)
    return out


def launch_set(root, scope, **values):
    """يكتب في entry["launch_props"][scope]. القيمة "auto" تحذف المفتاح (يرجع الاختيار للبرنامج)."""
    e = lib_get(root) or {}
    lc = json.loads(json.dumps(e.get("launch_props") or {}))
    d = lc.setdefault(scope, {})
    for k, v in values.items():
        if v == "auto":
            d.pop(k, None)
        else:
            d[k] = v
    lib_set(root, launch_props=lc)
    return lc


def launch_history_add(root, item):
    e = lib_get(root) or {}
    lc = json.loads(json.dumps(e.get("launch_props") or {}))
    h = (lc.get("history") or []) + [dict(item, t=item.get("t") or time.time())]
    lc["history"] = h[-LAUNCH_HISTORY_MAX:]
    lib_set(root, launch_props=lc)


def _join_overrides(*parts):
    return ";".join(p for p in parts if p)


_MSYNC_CACHE = {}


def wine_supports_msync(wine):
    """هل يدعم Wine هذا Msync (أسرع على الماك)؟ من ntdll.so نفسه، مرة لكل Wine."""
    if not wine:
        return False
    if wine in _MSYNC_CACHE:
        return _MSYNC_CACHE[wine]
    nt = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(wine))), "lib", "wine", "x86_64-unix", "ntdll.so")
    ok = False
    try:
        with open(nt, "rb") as f:
            ok = b"msync_init" in f.read()
    except OSError:
        pass
    _MSYNC_CACHE[wine] = ok
    return ok


def launch_env(profile, base_env, dx, stack_dir, stack=None, wine=None):
    """(env، قائمة WINEDLLOVERRIDES المضافة، مكتبات تُنسخ إلى البيئة [(المصدر، system32|syswow64)]).
    الرسوميات: DXVK لـ DirectX 10/11 افتراضياً (كما قبل 5.141.0)، ومكتبات Wine نفسها لغيرها.
    stack: الطريقة المختارة (graphics_pick)، وstack_dir مجلد مكتباتها. بلا stack: DXVK لـ DirectX 11 كما كان."""
    env = fna_keyboard_env(dict(base_env))
    added = []
    if stack is None:
        g = profile.get("graphics") or "auto"
        stack = ("dxvk" if dx == "11" else "wined3d") if g == "auto" else g
    st = GRAPHICS_STACKS.get(stack) or GRAPHICS_STACKS["wined3d"]
    copies = []
    if st["dlls"] and stack_dir:  # DXVK وDXMT وVKD3D: مكتبات native في بيئة اللعبة تحل محل مكتبات Wine
        added.append("%s=n,b" % ",".join(st["dlls"]))
        for k, v in (st.get("env") or {}).items():
            env.setdefault(k, v)  # DXVK_ASYNC: أقل تقطيعاً أثناء بناء المظللات أول مرة
        copies = [(os.path.join(stack_dir, arch, n + ".dll"), sub) for arch, sub in (("x64", "system32"),
                                                                                      ("x32", "syswow64"))
                  for n in st["dlls"] if os.path.isfile(os.path.join(stack_dir, arch, n + ".dll"))
                  or stack == "dxvk"]
    user_ovr = ["%s=%s" % (k, v) for k, v in (profile.get("dll_overrides") or {}).items()]
    # الرسوميات قبل ما في البيئة (كما كان)، وما اختاره اللاعب بعده فيغلبه Wine (آخر قيمة للمكتبة هي المعتمدة)
    env["WINEDLLOVERRIDES"] = _join_overrides(*(added + [env.get("WINEDLLOVERRIDES", "")] + user_ovr))
    added += user_ovr
    ms = profile.get("msync", "auto")
    if ms is not False and ms != "off" and wine_supports_msync(wine):
        env["WINEMSYNC"] = "1"  # تزامن عبر Mach: أقل استهلاكاً للمعالج من التزامن عبر wineserver
    if profile.get("hud"):
        env.update(st.get("hud") or {})
    fps = int(profile.get("fps_limit") or 0)
    if fps > 0:
        if st.get("fps"):
            env[st["fps"]] = str(fps)
        if stack == "dxmt":
            env["DXMT_CONFIG"] = env.get("DXMT_CONFIG", "") + "d3d11.preferredMaxFrameRate=%d;" % fps
    for k, v in (profile.get("env") or {}).items():
        env[str(k)] = str(v)
    wine_no_debugger(env)
    if not env["WINEDLLOVERRIDES"]:
        env.pop("WINEDLLOVERRIDES")
    return env, added, copies
