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
    for scope in ("auto", "user"):
        for k, v in (lc.get(scope) or {}).items():
            if k in out and v != "auto":
                out[k] = v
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
