# @arabizer-part indent=0
# ================= «العب بدون تعريب»: تبديل فوري بين ملفات اللعبة الأصلية والمعرّبة =================
# لا نسخ ولا ترجمة: كل ملف معرّب يُنقل (rename) إلى مجلد مخفي بجانب النسخة الاحتياطية، وترجع النسخة
# الأصلية مكانه؛ وما أضافه التعريب (إضافات، خطوط، أرشيفات ترقيع) يُنقل جانباً كذلك. الضغطة الثانية تعكس
# كل ذلك. كل خطوة تتحمّل التكرار، فانقطاع في المنتصف يُكمَل بالضغطة التالية بلا فقد أي ملف.
ORIG_STASH = ".arabizer_arabic"  # يبدأ بنقطة: تتخطاه عمليات البحث في الملفات والمحركات
ORIG_STATE = "state.json"
_ORIG_META = {"memory.json", "installed.json", "unity_assets.json", "unity_assets_summary.txt",
              "unity_assets_apply.log", "unity_scan_cache.json", "system4_fonts.json", "kag_patch.txt",
              "qnav_overlay.css", "fingerprint.json"}


def _orig_roots(folder):
    """مجلدات اللعبة التي فيها تعريب مطبّق الآن (نسخة احتياطية حالية، لا «مستعادة» قديمة)."""
    return [r for r in find_backups(folder) if os.path.isdir(os.path.join(r, BACKUP_DIR))]


def _orig_backup_rels(root):
    b = os.path.join(root, BACKUP_DIR)
    out = []
    for r, ds, names in os.walk(b):
        ds.sort()
        for nm in sorted(names):
            if r == b and nm in _ORIG_META:
                continue
            out.append(os.path.relpath(os.path.join(r, nm), b))
    return out


def _orig_installed(root):
    try:
        with open(os.path.join(root, BACKUP_DIR, "installed.json"), encoding="utf-8") as fh:
            return [x for x in json.load(fh) if isinstance(x, str) and x and not os.path.isabs(x)
                    and ".." not in x.replace("\\", "/").split("/") and x.split("/")[0] != BACKUP_DIR]
    except (OSError, ValueError):
        return []


def _orig_move(src, dst):
    """ينقل ملفاً أو مجلداً، ولا يكتب فوق شيء موجود. يرجع True إن نُقل."""
    if not os.path.lexists(src) or os.path.lexists(dst):
        return False
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        os.replace(src, dst)
    except OSError:
        import shutil
        shutil.move(src, dst)  # قرص آخر (نادر): نسخ ثم حذف
    return True


def orig_mode_on(folder):
    """هل اللعبة الآن بملفاتها الأصلية بالزر «العب بدون تعريب»؟"""
    try:
        return any(os.path.isfile(os.path.join(r, ORIG_STASH, ORIG_STATE)) for r in find_backups(folder))
    except Exception:  # noqa
        return False


def orig_mode_available(folder):
    """فيها تعريب مطبّق يمكن إيقافه مؤقتاً (أو هي الآن بدون تعريب)."""
    if orig_mode_on(folder):
        return True
    for r in _orig_roots(folder):
        try:
            if any(n not in _ORIG_META for n in os.listdir(os.path.join(r, BACKUP_DIR))) or _orig_installed(r):
                return True
        except OSError:
            pass
    return False


def _orig_resign(root, rels):
    for a in {rel.split(".app" + os.sep, 1)[0] + ".app" for rel in rels if ".app" + os.sep + "Contents" in rel}:
        _mac_resign(os.path.join(root, a), lambda *_: None)


def _orig_off_one(root):
    """التعريب ← الأصل في مجلد واحد. يرجع عدد الملفات التي تبدّلت."""
    st = os.path.join(root, ORIG_STASH)
    bdir = os.path.join(root, BACKUP_DIR)
    rels, inst = _orig_backup_rels(root), _orig_installed(root)
    os.makedirs(st, exist_ok=True)
    state = {"rels": rels, "installed": inst, "rpyc": [], "t": time.time()}
    with open(os.path.join(st, ORIG_STATE), "w", encoding="utf-8") as fh:  # أولاً: علامة أن التبديل بدأ
        json.dump(state, fh, ensure_ascii=False)
    n = 0
    have = set(rels)
    for rel in rels:
        dst = os.path.join(root, rel)
        _orig_move(dst, os.path.join(st, "files", rel))
        if rel.endswith(".rpy") and rel + "c" not in have and _orig_move(dst + "c", os.path.join(st, "files", rel + "c")):
            state["rpyc"].append(rel + "c")  # Ren'Py يفضّل ‎.rpyc‎ الأحدث: نبعد المعرّب كي يُبنى من الأصل
        n += _orig_move(os.path.join(bdir, rel), dst)
    for rel in inst:
        n += _orig_move(os.path.join(root, rel), os.path.join(st, "added", rel))
    with open(os.path.join(st, ORIG_STATE), "w", encoding="utf-8") as fh:
        json.dump(state, fh, ensure_ascii=False)
    _orig_resign(root, rels)
    return n


def _orig_on_one(root):
    """الأصل ← التعريب في مجلد واحد."""
    import shutil
    st = os.path.join(root, ORIG_STASH)
    try:
        with open(os.path.join(st, ORIG_STATE), encoding="utf-8") as fh:
            state = json.load(fh)
    except (OSError, ValueError):
        state = {}
    bdir = os.path.join(root, BACKUP_DIR)
    rels = state.get("rels") or []
    n = 0
    # عكس ترتيب _orig_off_one: ما أضافه التعريب يرجع أولاً ثم الملفات. مجلد مضاف قد يحوي ملفات لها نسخة احتياطية
    # (WOLF: ‎Data/BasicData‎ المفكوك وفيه ‎DataBase.dat‎)؛ لو رجعت الملفات أولاً أنشأت المجلد، فيُرفض رجوع المجلد
    # كله وتبقى اللعبة بأربعة ملفات («Failed to read database file SysDataBase.dat»)
    for rel in state.get("installed") or []:
        n += _orig_move(os.path.join(st, "added", rel), os.path.join(root, rel))
    for rel in rels:
        dst = os.path.join(root, rel)
        _orig_move(dst, os.path.join(bdir, rel))  # الأصل يرجع للنسخة الاحتياطية
        n += _orig_move(os.path.join(st, "files", rel), dst)
    have = set(rels)
    for rel in [r_ + "c" for r_ in rels if r_.endswith(".rpy") and r_ + "c" not in have]:
        p = os.path.join(root, rel)
        if os.path.isfile(p):  # بناه Ren'Py من الأصل أثناء اللعب: يُبنى ثانية من المعرّب
            os.remove(p)
        _orig_move(os.path.join(st, "files", rel), p)
    left = [os.path.join(r_, f) for r_, _, fs in os.walk(st) for f in fs if f != ORIG_STATE]
    if left:  # لا نحذف ملفاً لم يرجع لمكانه: نُبقي المجلد ونسجّل ذلك
        print("orig_mode: بقيت %d ملفات في %s" % (len(left), st))
        os.remove(os.path.join(st, ORIG_STATE))
        os.replace(st, st + "_left_%d" % int(time.time()))
    else:
        shutil.rmtree(st, ignore_errors=True)
    _orig_resign(root, rels)
    return n


def orig_left_recover(root):
    """يكمل رجوع تعريب تركه إصدار سابق ناقصاً (مجلد ‎.arabizer_arabic_left_…‎): كل ملف يرجع لمكانه في اللعبة،
    وما كان مكانه مشغولاً بالمعرّب فهو الأصل ويرجع للنسخة الاحتياطية. لا يكتب فوق ملف ولا يحذف ملفاً. True إن أصلح."""
    import shutil
    bdir, fixed = os.path.join(root, BACKUP_DIR), False
    try:
        lefts = sorted(n for n in os.listdir(root) if n.startswith(ORIG_STASH + "_left_"))
    except OSError:
        return False
    for name in lefts:
        st = os.path.join(root, name)
        for tree in ("added", "files"):
            base = os.path.join(st, tree)
            for r_, _ds, fs in os.walk(base):
                for f in fs:
                    src = os.path.join(r_, f)
                    rel = os.path.relpath(src, base)
                    if _orig_move(src, os.path.join(root, rel)) or (
                            tree == "added" and os.path.isdir(bdir) and _orig_move(src, os.path.join(bdir, rel))):
                        fixed = True
        if not any(fs for _r, _d, fs in os.walk(st)):
            shutil.rmtree(st, ignore_errors=True)
    return fixed


def orig_mode_set(folder, off):
    """off=True: العب بالملفات الأصلية (التعريب محفوظ جانباً). off=False: أرجع التعريب. يرجع عدد الملفات."""
    n = 0
    for r in find_backups(folder):
        orig_left_recover(r)
    if off:
        for r in _orig_roots(folder):
            if not os.path.isfile(os.path.join(r, ORIG_STASH, ORIG_STATE)):
                n += _orig_off_one(r)
    else:
        for r in find_backups(folder):
            if os.path.isfile(os.path.join(r, ORIG_STASH, ORIG_STATE)):
                n += _orig_on_one(r)
    lib_set(folder, original=True if off else None)
    return n
