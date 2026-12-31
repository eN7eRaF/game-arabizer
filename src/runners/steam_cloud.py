# @arabizer-part indent=0
# ================= تعارض الحفظ السحابي =================
# تغيّر الحفظ على هذا الجهاز وعلى جهاز آخر معاً: ستيم يتوقف قبل تشغيل اللعبة وينتظر جواباً في نافذته المخفية
# ‎(«waiting for user response to SynchronizingCloud "cloudconflict"»)‎. هو يعلّم كل ملف متعارض في سجل مزامنة اللعبة
# ‎(remotecache.vdf: syncstate 4)‎ ومعه وقت النسختين. الجواب يُكتب في السجل نفسه وستيم مغلق، ثم يزامن هو كعادته:
# لا نحذف حفظاً ولا نرفعه ولا ننزّله بأنفسنا. جُرّب على حفظ حقيقي ‎(Digimon Survive، 2026-12-28)‎.
_CLOUD_CONFLICT = "4"
# أين يحفظ ستيم كل نوع من الملفات ‎(root في السجل)‎: مجلد داخل مجلد المستخدم في بيئة ويندوز
_CLOUD_ROOTS = {"2": ("Documents",), "3": ("AppData", "Local"), "4": ("AppData", "Roaming"), "9": ("Saved Games",),
                "12": ("AppData", "LocalLow")}
STEAM_CLOUD_WAITS = {  # ما يتوقف عنده ستيم غير التعارض، وما يفعله اللاعب
    "syncfailed": "تعذرت مزامنة حفظك مع سحابة Steam. أعد المحاولة، أو فعّل «اللعب بلا اتصال» من إعدادات اللعبة.",
    "pendingcloudsessions": "اللعبة مفتوحة على جهاز آخر، أو لم يكتمل رفع حفظها منه. أغلقها هناك وانتظر رفع الحفظ، ثم أعد "
                            "المحاولة.",
}


class SteamCloudConflict(RuntimeError):
    """ستيم ينتظر أن يختار اللاعب أي حفظ يبقى."""


def _steam_user_dir(*parts):
    """مجلد الحساب في ستيم لويندوز، أو "" إن لم يكن فيه حساب."""
    sid = steamwin_logged_in()
    return os.path.join(steamwin_dir(), "userdata", str(int(sid) - 76561197960265728), *parts) if sid.isdigit() else ""


def _steam_cloud_cache(appid):
    """(مسار سجل المزامنة، محتواه، قسم اللعبة فيه)."""
    p = _steam_user_dir(str(appid), "remotecache.vdf")
    try:
        with open(p, encoding="utf-8", errors="surrogateescape") as f:
            d = vdf_load(f.read())
    except OSError:
        return p, {}, {}
    return p, d, d.get(str(appid)) or {}


def steam_cloud_conflicts(appid):
    """الملفات المتعارضة: [(اسمها في السحابة، وقت نسخة الجهاز، وقت نسخة السحابة)]."""
    num = lambda x: int(x) if str(x).isdigit() else 0  # noqa: E731
    return [(k, num(x.get("localtime")), num(x.get("remotetime"))) for k, x in _steam_cloud_cache(appid)[2].items()
            if isinstance(x, dict) and x.get("syncstate") == _CLOUD_CONFLICT]


def _steam_cloud_path(appid, name, root, game_dir):
    """مكان ملف من السحابة على الجهاز، أو "" إن لم نعرف مجلده."""
    parts = name.replace("\\", "/").split("/")
    if root == "0":
        return _steam_user_dir(str(appid), "remote", *parts)
    if root == "1":
        return os.path.join(game_dir, *parts)
    users = os.path.join(steamwin_prefix(), "drive_c", "users")
    if root in _CLOUD_ROOTS:
        for u in sorted(os.listdir(users) if os.path.isdir(users) else []):
            if u.lower() != "public":
                return os.path.join(users, u, *(_CLOUD_ROOTS[root] + tuple(parts)))
    return ""


def steam_cloud_backup(appid, game_dir):
    """ينسخ كل ملفات حفظ اللعبة على هذا الجهاز إلى مجلد بتاريخ اليوم. يعيد المجلد.
    RuntimeError إن كان ملف متعارض في مكان لا نعرفه: لا نستبدل حفظاً بلا نسخة منه."""
    import shutil
    out = os.path.join(CACHE_DIR, "save-backups", str(appid), time.strftime("%Y-%m-%d %H.%M.%S"))
    for name, x in _steam_cloud_cache(appid)[2].items():
        if not isinstance(x, dict):
            continue
        p = _steam_cloud_path(appid, name, x.get("root"), game_dir)
        if not p and x.get("syncstate") == _CLOUD_CONFLICT:
            raise RuntimeError("لا يعرف البرنامج مكان حفظ هذه اللعبة على جهازك، فلن يغيّره. افتح Steam وحل التعارض منه.")
        if p and os.path.isfile(p):
            dst = os.path.join(out, x.get("root") or "", *name.replace("\\", "/").split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(p, dst)
    return out


def steam_cloud_resolve(appid, game_dir, keep):
    """يختار الحفظ الباقي: «here» نسخة هذا الجهاز (يرفعها ستيم)، أو «cloud» نسخة السحابة (ينزّلها). ستيم يجب أن يكون
    مغلقاً. حفظ الجهاز يُنسخ أولاً دائماً. يعيد مجلد النسخة."""
    if steamwin_running():
        raise RuntimeError("Steam ما زال يعمل. أعد المحاولة بعد لحظة.")
    out = steam_cloud_backup(appid, game_dir)
    p, d, files = _steam_cloud_cache(appid)
    for x in files.values():
        if isinstance(x, dict) and x.get("syncstate") == _CLOUD_CONFLICT:
            # ستيم لا يأخذ بكلمة syncstate، بل يحكم من الوقتين: وقت الجهاز ≠ وقت الملف ← «عُدّل هنا» فيرفعه، ووقت السحابة ≠
            # وقتها عنده ← «نسخة أحدث هناك» فينزّلها. فنصفّر واحداً فقط: الاثنان معاً تعارض من جديد
            x["syncstate"] = "1"
            x.update({"localtime": "1", "time": "1"} if keep == "here" else {"remotetime": "1"})
    with open(p + ".part", "w", encoding="utf-8", errors="surrogateescape") as f:
        f.write(vdf_dump(d))
    os.replace(p + ".part", p)
    return out
