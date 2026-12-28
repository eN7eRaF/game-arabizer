# @arabizer-part indent=0
# ---------------- مكتبة ستيم لويندوز: إيقاف تنزيل وإزالة لعبة ----------------
# ستيم يعمل وحده في الخلفية: يكمل كل لعبة سجلها (appmanifest) يقول «تحتاج تحديثاً»، ولا يعلم أن اللاعب أوقف التنزيل
# أو حذف اللعبة في برنامجنا. فالإيقاف المؤقت يخفي السجل عنه (‎.hold‎) وهو مغلق، والإزالة تمحوه مع رابط اللعبة وما
# نزل منها. إن كانت لعبة تعمل عبره الآن لا يُغلق: يُؤجَّل العمل إلى تشغيله القادم (pending.json).

def _steamwin_pending_file():
    return os.path.join(steamwin_library(), "pending.json")


def _steamwin_pending():
    try:
        with open(_steamwin_pending_file(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _steamwin_pending_set(appid, what):
    """what: forget أو hold، أو None لإلغاء المؤجَّل (اللاعب نزّلها أو أضافها من جديد)."""
    d = _steamwin_pending()
    if what:
        d[str(appid)] = what
    elif d.pop(str(appid), None) is None:
        return
    os.makedirs(steamwin_library(), exist_ok=True)
    with open(_steamwin_pending_file(), "w", encoding="utf-8") as f:
        json.dump(d, f)


def _steamwin_manifest_path(appid):
    return os.path.join(steamwin_library(), "steamapps", "appmanifest_%s.acf" % appid)


def _steamwin_library_do(appid, what):
    """ينفّذ المطلوب على ملفات المكتبة، وستيم مغلق."""
    import glob
    import shutil
    mp = _steamwin_manifest_path(appid)
    if what == "hold":
        if os.path.isfile(mp):
            os.replace(mp, mp + ".hold")
        return
    apps = os.path.dirname(mp)
    inst = None
    for f in (mp, mp + ".hold"):
        try:
            with open(f, encoding="utf-8", errors="replace") as h:
                inst = (vdf_load(h.read()).get("AppState") or {}).get("installdir") or inst
            os.remove(f)
        except OSError:
            pass
    link = os.path.join(apps, "common", inst) if inst else ""
    if link and os.path.islink(link):  # الرابط فقط: ملفات اللعبة نفسها في مجلدها، وحذفها قرار من طلب الإزالة
        os.remove(link)
    shutil.rmtree(os.path.join(apps, "downloading", str(appid)), ignore_errors=True)
    for f in glob.glob(os.path.join(apps, "downloading", "state_%s_*" % appid)):  # حالة كل جزء (depot)
        os.remove(f)
    lfp = os.path.join(steamwin_dir(), "steamapps", "libraryfolders.vdf")
    try:
        with open(lfp, encoding="utf-8", errors="replace") as f:
            lf = vdf_load(f.read())
    except OSError:
        return
    for v in (lf.get("libraryfolders") or {}).values():
        if isinstance(v, dict) and isinstance(v.get("apps"), dict):
            v["apps"].pop(str(appid), None)
    with open(lfp, "w", encoding="utf-8") as f:
        f.write(vdf_dump(lf))


def steamwin_game_open():
    """لعبة من مكتبتنا تعمل الآن عبر ستيم لويندوز؟ إغلاق ستيم يغلقها."""
    import subprocess
    try:
        r = subprocess.run(["ps", "-axo", "command"], capture_output=True, text=True, timeout=10)
    except Exception:  # noqa
        return True
    rx = re.compile(r"%s[\\/]steamapps[\\/]common[\\/]" % re.escape(os.path.basename(steamwin_library())), re.I)
    return any(rx.search(x) for x in (r.stdout or "").splitlines())


def steamwin_library_change(appid, what):
    """يوقف تنزيل لعبة (hold) أو يزيلها من ستيم لويندوز (forget). ستيم المفتوح يُغلق أولاً، إلا إن كانت لعبة تعمل عبره
    فيُؤجَّل إلى تشغيله القادم. يعيد True إن تم الآن."""
    if not steamwin_installed():
        return False
    if steamwin_running():
        if steamwin_game_open():
            _steamwin_pending_set(appid, what)
            return False
        steamwin_shutdown()
    _steamwin_pending_set(appid, None)
    _steamwin_library_do(appid, what)
    return True


def steamwin_library_settle():
    """قبل تشغيل ستيم وهو مغلق: ما أُجّل من إيقاف وإزالة."""
    d = _steamwin_pending()
    if not d or steamwin_running():
        return
    for appid, what in d.items():
        _steamwin_library_do(appid, what)
        _steamwin_pending_set(appid, None)


def steamwin_unhold(appid):
    """اللاعب أكمل التنزيل أو شغّل اللعبة: يرجع السجل المخفي كما كان، ويُلغى أي عمل مؤجَّل عليها."""
    _steamwin_pending_set(appid, None)
    mp = _steamwin_manifest_path(appid)
    if os.path.isfile(mp + ".hold"):
        if os.path.isfile(mp):
            os.remove(mp + ".hold")
        else:
            os.replace(mp + ".hold", mp)
